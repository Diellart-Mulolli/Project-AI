# Introduction to AI: definitions, the Turing test, history

This page covers the learning outcomes of *Hyrje në AI* ([course README](https://github.com/adrianymeri/Artificial-Intelligence-2026/blob/main/README.md),
section 1; AIMA chapters 1 and 2). It is theory only, with a pointer to where each idea shows
up in this project. Sections 2 and 3 of the course are in [theory.md](theory.md).

---

## 1. Definitions of AI

AIMA sorts the definitions along two questions: does AI aim at **thinking** or at **acting**,
and is it measured against **humans** or against an ideal of **rationality**?

| | Like a human | Rationally |
|---|---|---|
| **Thinking** | *Thinking humanly*: the cognitive-modelling approach. Build programs whose steps match how people think, tested against psychology experiments and brain imaging (Haugeland 1985, Bellman 1978). | *Thinking rationally*: the "laws of thought". Correct inference in logic, from Aristotle's syllogisms to logic programming (Charniak & McDermott 1985, Winston 1992). |
| **Acting** | *Acting humanly*: the Turing test approach. A machine is intelligent if its behaviour cannot be told apart from a person's (Kurzweil 1990, Rich & Knight 1991). | *Acting rationally*: the **rational agent**. Do whatever is expected to achieve the best outcome, given what the agent knows (Poole et al. 1998, Nilsson 1998). |

AIMA follows the last one, acting rationally. It is more general than "thinking rationally",
because correct inference is only one way to act well (pulling a hand off a hot stove is a reflex,
not a proof). It is also easier to test than the two human-based definitions, because
rationality has a precise definition and human behaviour does not.

The name *artificial intelligence* comes from John McCarthy's 1955 proposal for the 1956
Dartmouth workshop.

**In this project:** every solver is a rational agent in the narrow sense of AIMA chapter 3, a
*problem-solving agent*. It gets a goal (a valid schedule, a full grid, the goal board), searches
for an action sequence offline, and only then acts.

## 2. The Turing test

Alan Turing, *Computing Machinery and Intelligence* (Mind, 1950), replaced the question "can
machines think?" with a test he called the **imitation game**:
- an interrogator chats in writing with two hidden partners, a person and a machine;
- the machine passes if the interrogator cannot reliably tell which one is the machine.

Turing predicted that by about 2000 a machine would fool an average interrogator 30% of the time
after five minutes of questions.

To pass, a computer needs four abilities, which are still the main fields of AI:

| Ability | What for |
|---|---|
| natural language processing | to talk with the interrogator |
| knowledge representation | to store what it knows or hears |
| automated reasoning | to answer questions and draw new conclusions |
| machine learning | to adapt to new situations and find patterns |

The **total Turing test** adds a video signal and objects to hand over, so it also needs
**computer vision** and **robotics**.

Criticism and practice:
- Searle's *Chinese room* (1980) argues that passing the test shows only symbol manipulation,
  not understanding.
- Weizenbaum's ELIZA (1966) fooled some users with simple pattern matching, which shows the test
  depends on how hard the interrogator tries.
- AI research spends little effort on passing the test itself. As AIMA puts it, aircraft were
  built by studying aerodynamics, not by copying birds.

## 3. History of AI

AIMA chapter 1.3 splits the history into periods.

| Period | Main events |
|---|---|
| **Gestation, 1943–1955** | McCulloch & Pitts' model of artificial neurons (1943); Hebb's learning rule (1949); Minsky & Edmonds build SNARC, the first neural-network computer (1951); Turing's paper (1950). |
| **Birth, 1956** | The Dartmouth workshop (McCarthy, Minsky, Shannon, Rochester) gives the field its name. Newell & Simon show the Logic Theorist, which proves theorems from *Principia Mathematica*. |
| **Early enthusiasm, 1952–1969** | Newell & Simon's General Problem Solver (GPS), built to imitate human problem solving; Samuel's checkers program that learned to beat its author; McCarthy's LISP (1958); Rosenblatt's perceptron; the Shakey robot at SRI, whose path planning produced A* (1968). |
| **A dose of reality, 1966–1973** | Programs that worked on toy problems failed on real ones. Machine translation was cut back (ALPAC report, 1966); Minsky & Papert's *Perceptrons* (1969) showed the limits of one-layer networks; the Lighthill report (1973) blamed the **combinatorial explosion** and ended most AI funding in the UK. |
| **Knowledge-based systems, 1969–1979** | Expert systems use domain knowledge instead of general search: DENDRAL (molecule structures), MYCIN (blood infections). |
| **AI becomes an industry, 1980–** | R1/XCON configures computers at DEC (1982); Japan's Fifth Generation project; then the "AI winter" of the late 1980s, when expert systems did not keep their promises. |
| **Return of neural networks, 1986–** | Back-propagation (Rumelhart, Hinton & Williams, 1986) trains networks with several layers. |
| **Scientific method, 1987–** | AI builds on probability and statistics: hidden Markov models in speech recognition, Pearl's Bayesian networks (1988). |
| **Intelligent agents, 1995–** | Whole agents in real environments; the Internet as an environment. |
| **Big data and deep learning, 2001–** | Very large data sets; AlexNet wins ImageNet (2012); the Transformer (2017); large language models such as ChatGPT (2022). |

Milestones in games and search:
- Deep Blue beats world chess champion Kasparov (1997);
- Chinook proves checkers is a draw (2007);
- Stanley wins the DARPA Grand Challenge for self-driving cars (2005);
- Watson wins *Jeopardy!* (2011);
- AlphaGo beats Lee Sedol at Go 4–1 (2016).

**In this project:**
- **Search came first.** The first AI programs (Logic Theorist, GPS) were search programs, as
  are the BFS, DFS and IDDFS of this project.
- **The combinatorial explosion** that ended the early enthusiasm is section 6 of
  [theory.md](theory.md). It is why Golfers stops at 7 weeks with uninformed search.
- **Missionaries and Cannibals** was used by Amarel (1968) to show that the *representation* of
  a problem decides how hard it is to search. This is the same point as the Golfers and
  N-Queens representations in this project.
- **The 8-puzzle** is the small version of the 15-puzzle, a craze around 1880. Finding the
  shortest solution of the n×n version is NP-hard (Ratner & Warmuth, 1986).

## 4. Agents and environments (AIMA chapter 2)

An **agent** perceives its environment through sensors and acts on it through actuators. A
**rational agent** picks the action expected to maximise its *performance measure*, given its
percepts so far and what it knows. An agent is described by its **PEAS**: Performance measure,
Environment, Actuators, Sensors.

The kind of environment decides which kind of agent works. All six problems of this project have
the simplest kind, which is why offline search (plan first, then act) is enough:

| Property | All six problems | Why |
|---|---|---|
| fully observable | yes | the state (grid, schedule, board, bank) is completely known |
| single agent | yes | no opponent; games (course section 7) are multi-agent |
| deterministic | yes | an action always leads to the same next state |
| sequential | yes | an early choice (a digit, a golfer, a move) limits later ones |
| static | yes | nothing changes while the agent searches |
| discrete | yes | finitely many states and actions |
| known | yes | the rules (constraints, legal moves) are given |

Example PEAS, Sudoku: the performance measure is a full grid with no broken row, column or box;
the environment is the 9×9 grid with its clues; the actuator writes a digit in a cell; the
sensor reads the grid.
