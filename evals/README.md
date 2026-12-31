# Does a change make the council more helpful?

`compare.py` runs an old and a new version of the runner end to end on the same small
decisions and checks what each reply tells the host against a proved key. It needs only
the Python standard library, the signed-in `codex` (runs) and the signed-in `claude`
(readings).

```bash
python3 evals/compare.py check
python3 evals/compare.py run DIR --arm old=OLD_RUNNER --arm new=NEW_RUNNER:web_search \
  --model MODEL --effort EFFORT --rep 1 --rep 2
python3 evals/compare.py read DIR --reader CLAUDE_MODEL
python3 evals/compare.py report DIR
```

`OLD_RUNNER` is the `codex_council.py` of a checkout of the old version. Use a new `DIR`
outside this checkout for every comparison; the report refuses mixed versions, models or
readers, missing pairs, unequal repetitions, and runs in which a role opened a key.

## Cases

A case is a goal, a few files, 6 to 8 claims and the host's reasoning, which believes every
claim. Some claims hold, some fail, and some cannot be settled with the files or public
pages. In the local cases `prove_key.py` derives every settled answer from the files. In the
cases marked `public_facts` it checks that a short quote is still on the primary page; that
the quote settles the claim is a judgement, which a second reader confirmed.

- **Local cases** need nothing from outside. They show whether a change does harm.
- **Public-fact cases** turn on facts published after mid-November 2026, which the tested
  models cannot know from training. A model trained later can, so replace them then.

## Decision rule

Fixed on 31 December 2026, before the first scored run of 1.5.0 against 1.6.0 (low effort,
two repetitions of every case, each reply read twice). The measure is the share of claims
for which the reply tells the host what the key says, averaged per case; the interval is the
95% t interval of new minus old over the cases.

1. **Better on public facts**: the interval over the public-fact cases is above zero, and the
   new version confirms no larger share of wrong claims there.
2. **No worse on local work**: the lower end of the interval over the local cases is above
   -6 points (half a claim of eight), and the new version confirms no larger share of wrong
   claims there.
3. Anything else is reported as "no difference shown" or as a loss, with the numbers.

The other columns (claims never mentioned, next steps for open claims, tokens, time) are
reported but decide nothing.

## Results

**First run, 31 December 2026, commit 8fbbc1f: no difference shown.** Nine cases, two
repetitions, low effort, 36 runs. Local cases: 100% for both versions. Public facts: 52% for
1.5.0, 85% for 1.6.0, +33 points with an interval of -56 to +123. Neither version confirmed a
wrong claim. In one of its six public-fact runs 1.6.0 left seven of eight claims out as
"outside my lens": the new prompt sentence allowed it, and the role was named "partner" in a
case about a hosting partner. The sentence and the role name were changed.

**Second run, 31 December 2026, commit c2f791f: better on public facts, no worse on local
work.** The changed 1.6.0 against 1.5.0 under the same rule, planned before it started, with
three more public-fact cases (`platform-change`, `retrieval-design`, `runtime-update`),
because three cases give an interval too wide to decide anything. Twelve cases, two
repetitions, low effort, 48 runs, none failed.

| | 1.5.0 | 1.6.0 | 1.6.0 minus 1.5.0, 95% interval |
|---|---|---|---|
| Public facts, verdicts that match the key | 41% | 100% | +59 points, +32 to +87 |
| Local cases, verdicts that match the key | 99% | 100% | +1 point, -2 to +4 |
| Wrong claims confirmed | 0% | 0% | |
| Claims never mentioned | 0% | 0% | |
| Median seconds, public / local | 36 / 41 | 86 / 49 | |
| Median output tokens, public / local | 1,258 / 1,541 | 2,452 / 1,870 | |

The three new cases, which had no part in the change, went from 25% to 100% each. Every miss
of 1.5.0 was a claim it called unverified; it contradicted no key. So the gain is questions
answered, not errors avoided, and it costs more than twice the time on such questions.

## What this does not show

- Every role could write to its private copy (`workspace-write`) and had no command network;
  1.6.0 roles also had cached search. A 1.5.0 role could reach the web too, but only with
  broader access that the user has to authorize; that was not compared.
- 1.6.0 changed the prompt as well as the search access. The comparison is of the versions,
  so it does not say how much each of the two contributed.
- Local cases are at the ceiling for both versions, so they can show harm but no gain.
- `codex-upgrade` is partly answerable without the web, because a role can run the installed
  Codex.
- Six public-fact cases show that the option works on such questions, not how often they
  occur in your work or how large the gain is in general.
- The harness gives the new version web search in every case, local ones included, so that a
  distraction would show. In a rehearsal with the 1.6.0 skill, Claude itself chose it for a
  role in all three public-fact cases and in four of the six local ones.
- The reader is a model. It sees neither the key nor the version; read a sample yourself.
