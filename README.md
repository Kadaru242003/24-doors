I say that the day after a late night, I watch more YouTube. My agent made me prove it.

# 24 Doors

Everyone believes something about themselves that they never checked. I have an agent, an unimpressed elf, and it wants evidence.

The records get locked on another computer, the vault. 24 weeks of them are sealed behind the doors of an ugly knitted advent calendar. I lock the bet first. Then the doors open, and each week says YES, NO or BLANK. The bet survives only with 18 YES out of 24. If every door were a coin flip, that would happen 1.13% of the time.

A bet gets one try. One set of doors allows five bets. At night, while nobody is watching, the elf makes one bet of its own under the same rule.

Made for Fly.io Hack-mas 2026.

**My result:** NOT PROVEN. 15 YES, 7 NO, 2 BLANK. I needed 18 YES.

**Page:** https://elf-bkdnk.sprites.app

**Video post:** link coming soon

The page shows my bet, my doors and my count. My records are not on it. They never went to Fly.io, Box or the language model: the same frozen code sealed and opened my weeks on my own computer. The only records on the two Sprites and in Box are Pip's. Pip is invented, and so is Pip's year.

## How it works

```
  you, on the page
        |
        v
  +-----------+   GET /open   28 open weeks   +-----------+
  | elf       | ----------------------------> | vault     |
  | the page  |   POST /bet   one try         | records   |
  | the bets  | ----------------------------> | the rule  |
  |           |                               |           |
  |           |   a sealed week, please       | 24 sealed |
  |           | ------------X                 | weeks     |
  +-----------+   Fly.io refuses              +-----------+
```

There are two Sprites. The vault has the records and the only connection to Box. The elf has the page and the language model.

1. The vault cuts a year into 52 weeks. It picks 24 at random and seals them. The elf may read the other 28, shuffled and without dates.
2. A bet has exactly four parts: a habit, an outcome, more or less, same day or next day.
3. The vault writes the bet down before it opens a door.
4. Each door compares the days that followed the habit with the days that did not, inside that one week. If the average went the way the bet said, YES. If it went the other way, NO. If there was nothing to compare, or a tie, BLANK. (A "next day" bet also needs the habit from the day before the week began.) A BLANK does not count as a YES.
5. The doors come back in a random order. The answer never says which week was which, unless all 24 agree.

## Why the elf cannot cheat

- **The service grant.** The elf's Sprite has one grant, for the vault service that answers those two questions. A second service holds one of Pip's sealed weeks and would hand it to anyone who reached it. The elf has no grant for it. When the elf asks, the connection is reset. "Let him peek" on the page makes that request and shows the refusal it gets.
- **The network rules.** The elf's Sprite may not reach the internet. Its tries at an outside site and at Fly.io's public API both failed.
- **Code decides.** The verdict is a count in [`vault/vault.py`](vault/vault.py), which is frozen. [`vault/serve.py`](vault/serve.py) runs it and closes two small holes the review found, without touching the rule. No model has a vote. The same bet with the direction turned round still counts as a second try, and is refused.

This stops my agent. It does not stop me: I own both machines. For that, the rules and the test were frozen, and their fingerprints are in [`tests/FROZEN.txt`](tests/FROZEN.txt).

## The test, including the mark it failed

The pass marks were set before the run. The test makes 500 invented years with nothing in them, and 500 with one real habit planted. A planted habit moves its outcome by one standard deviation.

| What was tested | Result | Pass mark | |
|---|---|---|---|
| False bets that got through, one bet a year | 5 of 500 | at most 12 | PASS |
| Real habits that survived | **372 of 500** | at least 400 | **FAILED** |
| Empty years where at least one of five bets got through | 16 of 500 | none set | |
| Empty years where the picker sounded sure | 393 of 500 | none set | |

**The failed mark.** The rule missed 128 of 500 habits that were really there. I did not loosen it to pass. This is why the page says "not proven" and never "false". A bet that fails might be wrong. It might also be right, and too quiet for 24 weeks to show.

Before I opened my own doors, the page showed Pip, an invented person with a real habit planted. Before the runs with the real Box and the real model I said the page would show the third, whatever it was. It got 19 of 24, PROVEN. The others got 17 (NOT PROVEN), 20 and 21. All four used the same invented year and drew the 24 sealed weeks again, so they are not four separate tests ([`docs/RUNS-REAL.txt`](docs/RUNS-REAL.txt)). Four earlier runs, on other invented years and with stand-ins, got 19, 19, 20 and 16. Try "Now you" a few times to see real habits missed.

**The sure picker.** The picker in this test is plain code. It bets on the strongest pattern in the open weeks. In 393 of 500 years with nothing to find, that pattern looked convincing anyway. That is what the sealed doors are for.

The language model made 16 bets of its own in those four runs, and none survived. Nothing was planted for it to find, so that is the right answer. It has not been tested on 500 years.

## Trying to break in

[`tests/attack.py`](tests/attack.py) goes after the vault's two questions. It tries path tricks, a smuggled second request, malformed bets, the same bet 20 times at once, crashing the vault to get another try, and resealing to reset the count. A first review found that Pip's sealed weeks could be rebuilt from fixed seeds in the code, and that the open weeks could be put back in time order. Both are fixed and stay in the test. Attacks that work now: none. The output is in [`tests/ATTACKS.txt`](tests/ATTACKS.txt).

[`tests/machine.sh`](tests/machine.sh) runs inside the elf's Sprite and goes after the machine. It asks for the sealed week directly, with a made-up identity, through another port and with a swapped Host header. It tries to run a command on the vault, give itself a grant and change its own network rules. None got a sealed week. The output is in [`tests/MACHINE.txt`](tests/MACHINE.txt). The sealed service writes down every caller before it answers. In eight full runs of the whole loop, that log did not grow by one line.

Two more rounds of attack by fresh reviewers are in [`docs/REVIEW.md`](docs/REVIEW.md). [`sprites/full_run.sh`](sprites/full_run.sh) is the whole loop, and [`docs/RUNS-2-3.txt`](docs/RUNS-2-3.txt) is what two of the runs printed.

## Run it here

You need Python 3. There is nothing to install.

```
python3 elf/server.py
```

Then open http://localhost:8080. On your own computer, "Let him peek" says it is not live, because the refusal comes from Fly.io.

The tests:

```
python3 tests/years.py 500 final-
python3 tests/attack.py
python3 tests/test_page.py
python3 tests/test_visitors.py
python3 tests/test_connectors.py
python3 tests/test_review.py
python3 tests/test_own_belief.py
```

The first repeats the numbers in the table. To check that the frozen files have not changed:

```
tail -n +2 tests/FROZEN.txt | shasum -a 256 -c
```

## What is connected

| Part | Status |
|---|---|
| Two Sprites, and the refusal between them | Working |
| Box, for the records | Working, with Pip's invented year. The vault may read one file and replace one other, and nothing else in the account |
| Hugging Face, for the elf's model | Working. `google/gemma-4-31B-it` picks the elf's bets and writes its remarks. Code checks each remark and drops any that claims more than the verdict |
| Pinecone | Not connected yet |
| Deepgram | Not connected yet |
| The nightly run | On for December 29 to 31, always with invented Pip. The vault draws 24 weeks again from Box, the elf makes one bet, and the page is filed in Box |
| My real bet | Opened once. NOT PROVEN, 15 of 24. Sealed and opened on my own computer, not on the vault Sprite |

Where a part is missing, the page says so. It does not make up an answer.

## What this cannot tell you

- Surviving means the pattern repeats. It does not mean one thing causes the other.
- Weekends can fool it. If a habit and an outcome both shift at weekends, they really do repeat together, with no link between them. In a separate check on 3,000 invented years with nothing planted, 0.6% of picked bets survived as tested. With weekend effects twice as strong it was 11.5%, and at three times, 36.9%. The frozen test does not cover this.
- Weeks next to each other are not fully independent. A bad fortnight can fill two doors. So 1.13% is the figure for fair coins, not a promise about a life.
- The rule misses real habits. See above, 128 times.
- The test used invented years. Real ones are messier.

## Who wrote what

The idea, the rules and the decisions are mine. Claude Code wrote the code and the text, including this page.
