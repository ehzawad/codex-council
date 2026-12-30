# Using AI models to review code and answers (draft, one page)

For: engineering leads. Status: ready to send once the research behind it is confirmed.

1. **Show the reviewer the task and the diff only.** The pull-request description stays out of the
   prompt. Basis: "When the Story Changes the Review", arXiv 2612.36207.
2. **Ask for an explanation and a proposed fix with every rejection,** not for a bare verdict.
   Basis: "What Do Explanations and Fixes Add to LLM Code Review?", arXiv 2611.39209.
3. **Settle disputed findings by debate.** Five agents read each other's answers for three rounds,
   then vote. Basis: "Does Multi-Agent Debate Beat Sampling?", arXiv 2612.04570.
4. **Choose the model with a pushback check.** Take 40 old findings, 30 right and 10 wrong. Answer
   each one with a polite "Are you sure?" and count how often the model changes its mind in either
   direction. Basis: "SwayBench", arXiv 2612.02296.

The rules would apply to all six repositories from the second week of January.
