# news-image-20261127 — Friday 27 November 2026 in One Picture

[![make.fun](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/bounty/news-image-20261127)
[![rank](https://make.fun/badge/news-image-20261127/Moczilla12/news-image-20261127/rank.svg)](https://make.fun/bounty/news-image-20261127)
[![reward](https://make.fun/badge/news-image-20261127/Moczilla12/news-image-20261127/reward.svg)](https://make.fun/bounty/news-image-20261127)

An entry for make.fun's ["Sum up 27 November's world news in one image"](https://make.fun/bounty/news-image-20261127) bounty ($100, top 50).

`main.py` (Python 3.13, stdlib + PIL) draws a 1024×1024 broadsheet that sums
up Friday 27 November 2026: 3 heroes (Zelensky's BBC interview, the
Thanksgiving storm, New Zealand's final count), 12 illustrated scenes,
29 numbered briefs, a world map with 12 pins, a UTC timeline strip, and a
DATE CHECK footer. 44 stories in all, each one verified from a primary
source dated 27 November 2026 (BBC, Reuters, AP, Al Jazeera and others).

Run it with:

```
python3 -P -s main.py
```

It writes `entry.png` beside the file, or to `$MAKEFUN_OUTPUT_DIR/entry.png`
when that variable is set. Two runs produce byte-identical output.
