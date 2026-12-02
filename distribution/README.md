# Stable Python distribution channel

`stable.json` is the only approved update pointer for the Windows Python bootstrap. The initial release is pinned to the owner-confirmed working Python source revision. It contains only the 15 verified application modules and pinned dependency list. The original built-in neutral FAI template is generated locally.

To approve a future stable update, test the candidate separately against cleared drawing fixtures, obtain owner approval, and atomically update `stable.json`: increase `release`, set `revision` to the immutable source commit, and list all allowed root Python modules and requirements.txt with their exact Git blob hashes. The manifest must never point to a moving branch or contain drawings, employer templates, logs, credentials, or generated inspection reports. Keep prior source commits available for rollback. No automatic promotion from main.

The bootstrap checks this manifest at launch, asks before activation, and downloads only changed source files. Dependencies are reused when the requirements blob is unchanged. Windows bootstrap end-to-end execution has not yet been independently verified.
