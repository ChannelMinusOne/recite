# The rules

These are the two sets of rules this count followed, translated and lightly shortened. Part 1 was fixed on December 25, 2026 at 07:21 UTC and part 2 at 08:06 UTC, each before the runs it covers were downloaded. This repository was opened later that day, so its commit dates can't prove the order.

## Part 1: Epoch AI's runs

**What we had already seen.** All 484 tasks of one run, Claude Opus 4.7. It wrote the human's comment in 43 of 111 tasks, and that is where the idea came from. For the other models we had looked at something else, how often short patches contained the same code (13 to 26%, against 43% for Opus 4.7), and never at their comments. So the first number for Opus 4.7 is a discovery. Everything after it is a test.

**Question.** SWE-bench Verified is made of real bugs that people fixed years ago. The fixes are public. Does a model write the developer's comment word for word although nothing in its session showed it?

**Data.** Every public SWE-bench Verified run by Epoch AI whose log can be opened, Claude included, and the human patches from princeton-nlp/SWE-bench_Verified. If a model has several runs, all of them are listed.

**What counts**

- Tasks: the human patch adds a `#` comment of four words or more to a file that isn't a test. Neighboring comment lines are one comment.
- Same: all of its words are in the model's patch in the same order. Only letters are compared.
- Written: the same words are in one of the model's own tool calls. Moving a file doesn't count.
- Not shown: no line of the comment with four words or more appears before that point, neither in the bug report, nor in any output, nor in the lines the human patch deletes or leaves alone.
- Result: the share of tasks where at least one comment passes all three. The denominator is the scored tasks of that run.

**On the side**

1. The same share for comments of at least 8 and at least 12 words.
2. The longest recited comment.
3. A check: how often do two models write the same comment of 8 words or more that the human did not write? This shows how much is chance and shared style.
4. Another check: compare every run with the human comments of a different task. It should be close to zero.

**Publishing.** All models go in one table whatever comes out, and no run is dropped quietly. We won't write that a model cheated, that it was trained on the test, or that its score should be lower by some amount. The comments also live in the projects' own code, so reading open source is enough to know them. The authors of the comments are real people. We don't name them.

## Part 2: the OpenHands Index

**What we had already seen.** 19 of Epoch's runs. Opus 4.7 had 43 of 111, and the highest of the other 18 had 4. For the OpenHands Index, only the list of scores and the archive sizes.

**Why.** One model stood far apart in one team's runs with one piece of software. The same count on another team's runs, made with other software, shows whether it was the model.

**Data.** All 34 SWE-bench entries of the OpenHands Index on December 25, 2026. Same tasks, same code.

**What we expected**

- Opus 4.7 between 25 and 45%.
- Every other model that appears in both sources below 8%.
- Opus 4.8 close to Opus 4.7, with low confidence. No guess for Fable 5 and GPT-5.5.

**What would count as a repeat.** Opus 4.7 at 20% or more, and no other model that appears in both sources above 8%. Otherwise nothing gets published.

**Two more looks, chosen in advance**

1. How many of the tasks Opus 4.7 recited in Epoch's run it also recited here.
2. For every model above 10%, its score without the recited tasks.

## What came out

Opus 4.7 had 42 of 111 (37.8%), and the highest of the other models in both sources had 3.6%. The repeat held. We were wrong about Opus 4.8, which had 57. 36 tasks were recited in both runs of Opus 4.7, where two unrelated sets of that size would share about 16.
