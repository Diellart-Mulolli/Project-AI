"""Generic search-tree construction and rendering (ASCII, Mermaid, Graphviz DOT).

A problem only has to provide
  initial             the start state
  successors(state)   yields (action, child_state, ok, note); ok=False marks a child
                      that breaks a constraint (it is drawn but never expanded)
  is_goal(state)
  label(state)        text of a node, '\n' separates lines
  inline(state)       one-line text of a node (ASCII tree)

Node status in the drawings
  goal      goal state
  path      on the solution path
  invalid   breaks a constraint -> pruned, the search backtracks
  repeated  state already in the tree (graph search) or on the path (cycle check)
  frontier  depth limit reached, not expanded
"""
from collections import deque


class Node:
    __slots__ = ("id", "state", "parent", "action", "depth", "status", "children", "on_path", "note")

    def __init__(self, nid, state, parent=None, action=None, status="open", note=""):
        self.id = nid
        self.state = state
        self.parent = parent
        self.action = action
        self.depth = parent.depth + 1 if parent else 0
        self.status = status
        self.children = []
        self.on_path = False
        self.note = note

    def path_states(self):
        node, states = self, []
        while node:
            states.append(node.state)
            node = node.parent
        return states[::-1]


# ------------------------------------------------------------------ searching
def bfs_solution(problem, max_states=1_000_000):
    """Breadth first graph search; returns the list of (action, state) from the root."""
    start = problem.initial
    parent = {start: None}
    queue = deque([start])
    while queue:
        state = queue.popleft()
        if problem.is_goal(state):
            path = []
            while state is not None:
                prev = parent[state]
                path.append((prev[1] if prev else None, state))
                state = prev[0] if prev else None
            return path[::-1]
        for action, child, ok, _ in problem.successors(state):
            if ok and child not in parent:
                parent[child] = (state, action)
                queue.append(child)
                if len(parent) > max_states:
                    return None
    return None


def build_tree(problem, max_depth, repeated="graph", max_nodes=2000):
    """Breadth first construction of the search tree down to max_depth.

    repeated = "graph": a state already in the tree is not expanded again
               "path" : a state equal to one of its ancestors is not expanded (cycle check)
               "none" : plain tree search, every state is expanded
    """
    root = Node(0, problem.initial)
    seen = {problem.initial}
    queue = deque([root])
    count = 1
    while queue:
        node = queue.popleft()
        if problem.is_goal(node.state):
            node.status = "goal"
            continue
        if node.depth == max_depth:
            node.status = "frontier"
            continue
        node.status = "expanded"
        ancestors = set(node.path_states()) if repeated == "path" else ()
        for action, child, ok, note in problem.successors(node.state):
            status = "open"
            if not ok:
                status = "invalid"
            elif (repeated == "graph" and child in seen) or (repeated == "path" and child in ancestors):
                status = "repeated"
            kid = Node(count, child, node, action, status, note)
            count += 1
            node.children.append(kid)
            if status == "open":
                seen.add(child)
                queue.append(kid)
            if count >= max_nodes:
                raise RuntimeError(f"tree has more than {max_nodes} nodes, use a smaller depth")
    return root


def build_path_tree(problem, solution):
    """Tree that expands only the nodes on the solution path; all their children are shown."""
    states = [s for _, s in solution]
    root = Node(0, problem.initial)
    root.on_path = True
    node, count = root, 1
    for depth in range(1, len(states) + 1):
        if problem.is_goal(node.state):
            node.status = "goal"
            break
        node.status = "expanded"
        on_path_so_far = set(states[:depth])
        nxt = None
        for action, child, ok, note in problem.successors(node.state):
            status = "open" if ok else "invalid"
            if ok and child in on_path_so_far:
                status = "repeated"
            kid = Node(count, child, node, action, status, note)
            count += 1
            node.children.append(kid)
            if nxt is None and depth < len(states) and ok and child == states[depth]:
                kid.on_path = True
                nxt = kid
        if nxt is None:
            break
        node = nxt
    return root


def mark_solution(root, problem, solution):
    """Set on_path for the nodes that follow the solution from the root."""
    states = [s for _, s in solution]
    node = root
    if node.state != states[0]:
        return
    node.on_path = True
    for state in states[1:]:
        node = next((c for c in node.children if c.state == state and c.status in ("open", "expanded", "goal", "frontier")), None)
        if node is None:
            return
        node.on_path = True


def walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.children))


def stats(root):
    counts = {}
    depth = 0
    for node in walk(root):
        counts[node.status] = counts.get(node.status, 0) + 1
        depth = max(depth, node.depth)
    counts["total"] = sum(counts.values())
    counts["depth"] = depth
    return counts


# ------------------------------------------------------------------ renderers
MARK = {"goal": " [GOAL]", "invalid": " [X pruned]", "repeated": " [repeated]", "frontier": " ...", "open": " ..."}


def to_ascii(root, problem):
    lines = [f"{problem.inline(root.state)}{' *' if root.on_path else ''}"]

    def rec(node, prefix):
        for i, child in enumerate(node.children):
            last = i == len(node.children) - 1
            star = " *" if child.on_path else ""
            note = f" ({child.note})" if child.note else ""
            lines.append(f"{prefix}{'└── ' if last else '├── '}{child.action}: "
                         f"{problem.inline(child.state)}{MARK.get(child.status, '')}{note}{star}")
            rec(child, prefix + ("    " if last else "│   "))

    rec(root, "")
    return "\n".join(lines)


def _escape(text):
    for ch, code in (('"', "#quot;"), ("<", "#lt;"), (">", "#gt;")):
        text = text.replace(ch, code)
    return text.replace("\n", "<br/>")


def to_mermaid(root, problem, direction="TD"):
    out = [f"flowchart {direction}"]
    for node in walk(root):
        out.append(f'    n{node.id}["{_escape(problem.label(node.state))}"]')
        if node.parent:
            out.append(f'    n{node.parent.id} -->|"{_escape(str(node.action))}"| n{node.id}')
    classes = {"goal": [], "path": [], "invalid": [], "repeated": []}
    for node in walk(root):
        if node.status == "goal":
            classes["goal"].append(node.id)
        elif node.on_path:
            classes["path"].append(node.id)
        elif node.status in ("invalid", "repeated"):
            classes[node.status].append(node.id)
    out += [
        "    classDef goal fill:#b7e4c7,stroke:#1b4332,stroke-width:3px,color:#000",
        "    classDef path fill:#d8f3dc,stroke:#2d6a4f,stroke-width:3px,color:#000",
        "    classDef invalid fill:#ffccd5,stroke:#c9184a,stroke-dasharray:4,color:#000",
        "    classDef repeated fill:#e9ecef,stroke:#868e96,stroke-dasharray:4,color:#555",
    ]
    for name, ids in classes.items():
        if ids:
            out.append(f"    class {','.join(f'n{i}' for i in ids)} {name}")
    return "\n".join(out)


def to_dot(root, problem):
    colors = {"goal": "#b7e4c7", "invalid": "#ffccd5", "repeated": "#e9ecef"}
    out = ["digraph SearchTree {", '  node [shape=box, fontname="monospace"];']
    for node in walk(root):
        color = colors.get(node.status, "#d8f3dc" if node.on_path else "white")
        style = "filled,dashed" if node.status in ("invalid", "repeated") else "filled"
        label = problem.label(node.state).replace('"', '\\"').replace("\n", "\\n")
        out.append(f'  n{node.id} [label="{label}", style="{style}", fillcolor="{color}"'
                   f'{", penwidth=3" if node.on_path else ""}];')
        if node.parent:
            out.append(f'  n{node.parent.id} -> n{node.id} [label="{node.action}"];')
    out.append("}")
    return "\n".join(out)
