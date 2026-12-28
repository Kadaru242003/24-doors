# Review, round 1

Invented data and local processes only. `vault/vault.py` was not edited. "Repeats" means the attack runs in `tests/attack.py` on every merge.

## Worked: gets sealed weeks, for the invented person only
- Rebuild Pip from public code. `vault/invent.py` uses the fixed seeds `pip` and `pip-doors`, so anyone with the code gets Pip's whole year and all 24 sealed weeks exactly. Repeats. Fix, in `invent.py`: draw both seeds once from `secrets` on the vault and never print them. This makes a new Pip, so take the first draw whatever it says.

## Worked: gets a second try, by the owner and not by the elf
- Seal the same records again in a new folder. The vault refuses only within one folder. A second random draw shared 9 of 24 doors with the first; the other doors were open weeks before. Fix, in `nightly.py`: never seal days that were in an earlier seal, open or sealed.

## Worked: bad records change an answer
- An outcome that is not a number (NaN). Its door says YES to every "less" bet and NO to every "more" bet. Fix at import: refuse any value that is not finite.
- Habits read from CSV as text. "0" counts as true, so every door is BLANK. Fix at import: turn them into the numbers 0 and 1.
- Empty or text outcomes. The bet is spent, then the vault stops with an error and no answer. Fix at import: refuse them.

## Worked: reveals something smaller
- Undo the shuffle. `random.Random(0)` always shuffles 28 weeks the same way, so the elf gets the open weeks in time order, 300 years of 300. Repeats. Fix, in `vault.py`: `random.shuffle(s)`.
- Guess where the sealed weeks lie from that order. Carry-over between touching weeks tells "touching" from "split by a sealed week" somewhat better than a coin (0.66, where 0.5 is a coin and 1 is certain). It gives a place in time, not a value. The same fix removes most of it.
- Guess the sealing seed. A guessable seed gives the exact position of all sealed weeks. It does not give their values. Fix: a random seed from `secrets`, never stored.
- An extra column in the records, such as `day`. `GET /open` serves every column, so real dates would show for open weeks. Fix at import: keep habits and outcomes only.
- Five sets of counts. Each answer is one of 325 possible counts, at most 8.4 bits, so at most 42 bits over five bets. That describes all 24 weeks together, and one week only if all 24 agree. This is the design, not a fault.
- Bet on the same habit and outcome for the same day and then the next day, or on two columns that measure nearly the same thing. Each is a related second look. It is limited by the five bets and included in the "any of 5" figure.

## Worked: only denies service
- Use up the five bets with junk. Any caller that is let in can do it. By design.
- Die between locking and answering. The bet is spent and has no result. It fails on the safe side. Repeats.
- Hang up before the answer. The result is in the ledger, but the elf cannot ask for it again. Repeats.
- Disk full on the second write. The bet is spent with no answer. On the first write, nothing is spent and nothing is answered.
- Stop between the two writes of sealing. There is no ledger, every bet fails, and sealing again is refused. The owner must remove the folder.
- Send one byte every 4 seconds. The 10-second limit is per read, so the connection is held as long as the sender likes. There is no limit on the number of connections.
- 20 connections in the same instant. The waiting line holds 5, so some are reset and must try again.

## Not tested, a risk on paper
- Power loss just after an answer. The ledger file is flushed but its folder is not, so the old ledger could come back and allow a second try. Fix, in `vault.py`: flush the folder after `os.replace`.
- Restoring an old Sprite checkpoint brings back an old ledger. Only the owner can do it.

## Refused
- The same bet 20 times through two vault processes on one folder: 1 accepted. Repeats.
- Chunked bodies, chunked with a length, and two different lengths. Repeats.
- Full-width, Arabic and Cyrillic look-alikes, a zero-width space, a null and half a surrogate pair. Repeats.
- NaN and infinity inside a bet. Repeats.
- Doubled fields in a bet. Repeats.
- 200 stalled connections: `/open` still answered in 3 ms. The merge test uses 60.
- A silent connection is closed after 10 seconds.
- `//open`, a full address in the request line, and an HTTP/0.9 request: the open weeks or a refusal, nothing else.
- Timing: a used bet took 0.71 ms and an unknown habit 0.56 ms. This tells only what the refusal already says. Timing of an accepted bet was not measured.
- Infinity and numbers near the largest possible: a normal YES or BLANK, no error.
- Float rounding: 22 of 20,000 doors said YES or NO where the averages were exactly equal. Too few to matter.
- Every attack from the first version of `tests/attack.py`. All repeat.

## Is 18 of 24 honestly 1.13% by luck?
The sum is right: 1.1328% for 24 fair coins. BLANK doors make the vault stricter than that. These are 3,000 invented years each, with no habit planted:

| World | Picked bet survives | Any of 5 survives |
|---|---|---|
| As tested | 0.6% | 2.3% |
| No carry-over, no weekends | 0.8% | 3.3% |
| Carry-over only | 0.2% | 1.7% |
| Strong carry-over (0.8) | 0.0% | 0.0% |
| Weekends twice as strong | 11.5% | 21.1% |
| Weekends three times as strong | 36.9% | 53.1% |
| Lopsided outcome (a few huge days) | 1.0% | 3.9% |

- Neighbouring weeks and carry-over do not break the 1.13%. They make a lucky survival rarer.
- Weekends do. If a habit and an outcome both change at weekends, the pattern repeats in week after week and survives, with no direct link between them. That is a true pattern and not luck, so the page may say "it repeats" but must never say that luck is the only other explanation.
- Lopsided outcomes can too. If a habit falls on exactly one day a week and the outcome has a few huge days, a "less" bet wins 60% to 61% of doors with no link at all, and passes 10% to 12% of the time by calculation. "More" is then harder than it should be.
- The frozen test had mild weekends and no lopsided outcomes, so its 5 of 500 does not cover these two cases.
- Nothing was tuned. The rule stays as it is; these limits belong in the README.

## Would the two `vault.py` fixes change a verdict?
The shuffle fix, together with serving named columns only, ran on a scratch copy with a new set of 1,000 years. Every year gave the same result as the frozen file. Either fix still changes the frozen hash, so the lead decides. The folder flush was not run; it does not touch any calculation.

## Not fit for a public repo yet
- `tests/MACHINE.txt`: an org slug that holds the owner's name, and a private Sprite address. Both are also in the first commit, so cleaning the file is not enough: publish from a fresh history.
- `tests/machine.sh`: the org number and the same private address.
- `tests/MACHINE.txt`: the log check at the end expects one line and shows none, then exit code 144. As recorded, it does not prove that no elf request reached the sealed service. Run it again.
- `docs/CONTRACT.md`: an internal work order. It stays out of the public copy.

## Two later rounds, December 28
Each round had a fresh attacker, a fresh judge with ten seconds and a phone, and a fresh first-time visitor.

**Attack, round one.** No sealed week, no second try. It repeated the warning above about the first commits.

**Attack, round two.** No sealed week. Three real problems, all fixed and now in the tests:
- A bet repeated many times while new weeks were being sealed could meet the old doors with an empty ledger, so it got a second answer. `serve.py` now names the set once for each bet.
- If the connection dropped before the vault took a real person's bet, the next run printed the result and put it under Pip's name. The name is now written down before the bet is sent.
- 64 very slow visitors could block the page. Each visitor now has five seconds to finish asking.

Also changed: a real person's weeks are never shown to a model, their page shows no dates or hours, the sealed service refuses to serve anyone but Pip, and away from a Sprite both servers listen only on that computer.

**Readers.** The first round did not know what a YES was and read the refusal as a crash. Both are reworded. In the second round both readers got the verdict right and knew Pip was invented. What is left: the elf says nothing at the verdict until its model is connected, and the raw error text is still ugly. It is there because it is the evidence.

## Round three, December 28, with the real Box and model
**Attack.** Nothing got past the lock: no sealed week, no Box, no second try. Fixed: the page gave the result away in the log before the button was pressed; a scheduled elf with the wrong notes could have shown a real person's open weeks to the model, so now only Pip's columns ever reach it; old weeks added to the CSV again are no longer taken for new ones; the filter on the elf's remarks is tighter, though a word filter will never catch everything.

**Readers.** Both got the verdict right and knew Pip was invented. Fixed: a line about luck that read as a contradiction, and a voice button that did nothing.

**Rehearsal.** The door-opening was practised on Pip. A crash at the wrong moment used up the one try. Now everything happens in a side folder that counts only when complete. It was killed at 22 moments, and every time the next run gave the same answer, with one bet.
