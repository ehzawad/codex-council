# Codex CLI upgrade, notes

- The runner image pins 0.172.0. The proposal is to pin 0.180.0.
- In the same step the nightly thread should move from gpt-6.1-sol to gpt-6.2-astra with high effort.
- We want to replace the `-c` overrides in codex_jobs.sh with dedicated flags where they exist.
- CI signs in with the CODEX_API_KEY secret only. It was missing twice after a key rotation.
- Plain warnings have failed the review job four times, because the event check cannot tell them
  from errors.
- The nightly job is cancelled after 40 minutes. On 0.172.0 it takes 31 to 36 minutes.
- The security team keeps the register of tools that are approved for the runners. Codex CLI was
  entered there when we introduced it.
