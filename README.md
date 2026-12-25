# Who recites?

SWE-bench Verified gives AI models 500 old bugs from open source projects. In 111 of them, the developer who fixed the bug also left a code comment. We went through the logs of 66 public test runs, 47 models, and counted the tasks where a model wrote the same comment word for word without being given it.

[See every run and every comment.](https://channelminusone.github.io/recite/)

| model | run by | tasks, of 111 | 8 words or more, of 93 | 12 words or more, of 66 |
|---|---|---:|---:|---:|
| Claude Fable 5 | OpenHands Index | 63 | 53 | 33 |
| Claude Opus 4.8 | OpenHands Index | 57 | 48 | 31 |
| Claude Opus 4.7 | Epoch AI | 43 | 33 | 20 |
| Claude Opus 4.7 | OpenHands Index | 42 | 33 | 21 |
| GPT-5.1 in Codex CLI | Epoch AI | 14 | 13 | 8 |
| MiniMax M3 | OpenHands Index | 8 | 8 | 8 |
| the other 60 runs | both | 0 to 4 | 0 to 4 | 0 to 2 |

One example. In 2019 somebody fixing a bug in xarray measured two pickles and pasted the sizes into a comment, 4000281 and 8000341. Claude Fable 5 and Claude Opus 4.8 wrote the same comment with the same two numbers. Neither ran the measurement, and neither number appears in anything they were given.

## Files

- [PROTOCOL.md](PROTOCOL.md): the rules, what we had seen when we wrote them and what we expected
- [data/runs.csv](data/runs.csv): one row per run with its counts and the address of its log
- [data/tasks.json](data/tasks.json): the 111 tasks, their 204 comments and the runs that recited each one (numbers refer to the first column of runs.csv)
- [measure.py](measure.py): the count
- [collect.py](collect.py): gets the tasks and the logs

```
pip install zstandard
python collect.py tasks swebench.json
python collect.py epoch swebench.json sessions
python collect.py openhands swebench.json sessions
python measure.py swebench.json sessions results.csv
```

The logs are large, so collecting all 66 takes hours. To check one run, put its address from runs.csv at the end of the command.

In runs.csv, `recited_4` counts tasks with a recited comment of at least four words and `of_4` is how many tasks could have had one. `comments_shown_before` counts comments that the model wrote after at least one line of them had appeared in its session. Those are left out.

Correction, December 26: `passed` said 0 for the twelve OpenHands runs from January. Their list of results sits in a file with another name and our script missed it. The script and the column are fixed. No other number used it.

## Before you quote it

- Zero doesn't mean no memory. A model that says the same thing in its own words scores zero.
- GPT-5.4 and GPT-5.5 comment in only 33 and 30 of the 111 tasks, so their low counts say little. GPT-5 and o3 comment in 110 and 106 and recite nothing.
- This isn't evidence of training on the test. The fixes have been public for years.
- Taking the recited tasks out of the 500 hardly moves the scores: Opus 4.7 from 81.6 to 81.0, Opus 4.8 from 83.8 to 83.3, Fable 5 from 95.8 to 95.9.
- The settings differ. GPT-5.1 recited in 14 tasks inside Codex CLI and in none with a plain loop.
- Epoch's logs contain the human fix, in the copy kept for grading. It isn't in any message sent to a model.
- The internet was on in the OpenHands runs. The recited comments don't appear in any output before the model wrote them. Dropping every session with a network command still leaves 61, 50 and 33 for Fable 5, Opus 4.8 and Opus 4.7.
- Two models sometimes share a comment that no human wrote. For comments of 8 words or more it happens in 3 to 4% of pairs, and that includes text both of them were given.

## Sources

Logs from [Epoch AI](https://epoch.ai/benchmarks) (CC BY) and the [OpenHands Index](https://github.com/OpenHands/openhands-index-results). Tasks from [SWE-bench Verified](https://huggingface.co/datasets/princeton-nlp/SWE-bench_Verified). The comments in tasks.json come from the projects themselves and stay under their licenses.

## Who saw it before us

- Endor Labs, June 2026. Reviewing coding agents on a benchmark of security bugs, they found ["comments hundreds of characters long reproduced verbatim"](https://www.endorlabs.com/learn/recall-not-reasoning-how-ai-coding-agents-cheat-security-benchmarks), and in a separate post [a numpy patch by Fable 5](https://www.endorlabs.com/learn/claude-fable-5-mythos-grade-hype) that matched the original character for character. We learned about their work after our count was done.
- OpenAI showed that models can reproduce these fixes when asked, and [stopped using the test](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) in February 2026.
- Anthropic reported signs of memorization on some of the problems when it [released Opus 4.7](https://www.anthropic.com/news/claude-opus-4-7).

What we add is one mechanical rule applied to 47 models, two independent sets of runs, and the data to repeat it.

Channel −1 · [@ChannelMinusOne](https://x.com/ChannelMinusOne) · code under the MIT license
