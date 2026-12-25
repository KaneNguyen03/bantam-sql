# QA logs

Test logs and QA reports. Each plan entry adds one file, `entry-NN-<name>.md`, with the commands it ran, their results, every new gate shown failing once on a planted fault, and anything not verified. Logs name no machine, private address or absolute local path.

- [entry-01-scaffold.md](entry-01-scaffold.md): plan entry 1, the scaffold and CI: the three gates green in both languages, each gate failing once on a planted fault (lint error, type error, failing test, and a planted comment in Python and in TypeScript), and a fresh clone reproducing a green check.
