"""Lexicon sentiment for feedback comments, before vs after launch.

Each comment scores (positive hits - negative hits) / (positive + negative hits), so -1 to 1.
A lexicon word preceded within three words by a negation (not, no, never, n't, hardly,
without) flips sign. Net sentiment for a period = share of positive comments - share of
negative comments. The shift is after - before, in points. Same text, same score.

Extend the lexicon in POSITIVE / NEGATIVE (see CONTRIBUTING.md).
"""

from __future__ import annotations

import re
from collections import Counter

from .models import Comment

POSITIVE = frozenset(["love", "loved", "loves", "lovely", "great", "awesome", "amazing", "excellent", "fantastic", "brilliant", "perfect", "easy", "easier", "easiest", "fast", "faster", "quick", "quicker", "quickly", "smooth", "simple", "simpler", "helpful", "handy", "convenient", "intuitive", "useful", "nice", "good", "better", "best", "clear", "clean", "reliable", "works", "working", "saves", "saved", "save", "time-saver", "delightful", "enjoy", "enjoyed", "happy", "pleased", "glad", "impressed", "seamless", "effortless", "finally", "wonderful", "favourite", "favorite", "recommend", "thanks", "thank"])
NEGATIVE = frozenset(["hate", "hated", "hates", "awful", "terrible", "horrible", "bad", "worse", "worst", "slow", "slower", "slowest", "broken", "bug", "buggy", "bugs", "crash", "crashes", "crashed", "confusing", "confused", "annoying", "annoyed", "frustrating", "frustrated", "useless", "clunky", "hard", "harder", "difficult", "wrong", "missing", "lost", "error", "errors", "fail", "failed", "fails", "failing", "glitch", "glitchy", "laggy", "lag", "freeze", "freezes", "stuck", "disappointed", "disappointing", "ugly", "cluttered", "messy", "hidden", "duplicate", "duplicated", "charged", "overcharged", "complicated", "unclear", "unreliable", "irritating", "wtf", "ridiculous", "refund", "cancel", "cancelled"])
NEGATIONS = frozenset(["not", "no", "never", "without", "hardly", "barely", "isn't", "wasn't", "don't", "doesn't", "didn't", "can't", "couldn't", "won't", "nothing", "nor"])
STOP = frozenset(["a", "an", "the", "and", "or", "but", "if", "then", "so", "to", "of", "in", "on", "at", "for", "with", "from", "by", "as", "is", "are", "was", "were", "be", "been", "it", "its", "it's", "this", "that", "these", "those", "i", "me", "my", "we", "our", "you", "your", "they", "them", "their", "he", "she", "his", "her", "just", "really", "very", "too", "also", "can", "could", "would", "should", "will", "do", "does", "did", "have", "has", "had", "not", "no", "get", "got", "app", "when", "what", "which", "who", "how", "all", "any", "some", "more", "most", "than", "there", "here", "up", "out", "about", "into", "over", "after", "before", "again", "still", "now", "even", "much", "many", "one", "only", "own", "same", "other", "such"])
WORD_RE = re.compile(r"[a-z][a-z'\-]*")


def tokens(text: str) -> list[str]:
    return WORD_RE.findall(text.lower().replace("’", "'"))


def score(text: str) -> float:
    words = tokens(text)
    pos = neg = 0
    for i, w in enumerate(words):
        sign = 1 if w in POSITIVE else -1 if w in NEGATIVE else 0
        if not sign:
            continue
        window = words[max(0, i - 3): i]
        if any(x in NEGATIONS or x.endswith("n't") for x in window):
            sign = -sign
        if sign > 0:
            pos += 1
        else:
            neg += 1
    return 0.0 if pos + neg == 0 else (pos - neg) / (pos + neg)


def net(comments: list[Comment]) -> float | None:
    if not comments:
        return None
    pos = sum(1 for c in comments if c.score > 0)
    neg = sum(1 for c in comments if c.score < 0)
    return (pos - neg) / len(comments)


def themes(before: list[Comment], after: list[Comment], top: int = 5,
           min_count: int = 3, exclude: list[str] | set[str] | None = None
           ) -> list[tuple[str, int, int]]:
    """Words whose share of comments rose most after launch: (word, before n, after n)."""
    skip = set(exclude or ())

    def doc_freq(cs: list[Comment]) -> Counter[str]:
        c: Counter[str] = Counter()
        for cm in cs:
            c.update({w for w in tokens(cm.text) if w not in STOP and len(w) > 2
                      and w not in skip})
        return c

    fb, fa = doc_freq(before), doc_freq(after)
    nb, na = max(1, len(before)), max(1, len(after))
    rising = [(w, fb[w], n) for w, n in fa.items() if n >= min_count
              and n / na - fb[w] / nb > 0.05]
    rising.sort(key=lambda t: (-(t[2] / na - t[1] / nb), t[0]))
    return rising[:top]
