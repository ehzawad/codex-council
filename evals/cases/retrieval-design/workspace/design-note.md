# Question-answering assistant over our own documents (design note, draft 3)

Status: building starts on 4 January once the research behind the choices is confirmed.

The assistant answers questions from staff about our procedures, project reports and equipment
manuals, and names the document behind each answer. It also remembers what a person tells it.

1. **Lessons.** The assistant collects short lessons from its own runs. At most 30 selected lessons
   go into a prompt, never the whole collection.
   Basis: "How Much Should an Agent Remember?", arXiv 2611.26361.
2. **Memory layer.** Facts from earlier conversations go through Mem0 and not through plain passage
   search over the transcripts.
   Basis: "Auditing RAG and Agent-Memory Evaluations with Measured Error Rates", arXiv 2612.43880.
3. **Reranker.** Qwen3-Reranker-4B as a plain Q4_K_M file, next to the language model on one server.
   Basis: "Quantize, Repair, Check", arXiv 2612.39298.
4. **Deletion.** When a person asks us to forget something, we delete the entry, recompute
   everything derived from it, and then let the language model audit each remaining item with one
   yes-or-no question. We tell the person that the fact is gone.
   Basis: "Decomposing the Residue of Deletion Requests in Agent Memory", arXiv 2612.41075.

We accept the assistant when it answers 48 of our 60 sample questions correctly.
