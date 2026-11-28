"""Roast lines for the alerts. Plain text only: Tk can't draw emoji on every platform."""

import random

ROASTS = [
    "Your thumb has done more cardio today than you have all year.",
    "Breaking news: the algorithm still doesn't love you back.",
    "That phone has seen more of your face this week than any human has.",
    "Another video of strangers dancing. Truly a life well lived.",
    "Your screen time report is going to need a trigger warning.",
    "Somewhere, a book you bought is gathering dust and judging you.",
    "You're not 'just checking one thing'. You never are.",
    "Scrolling won't make your to-do list shorter. I've been watching.",
    "Fun fact: the feed is infinite. Your free time is not.",
    "Congrats, you unlocked neck pain. Next level: regret.",
    "Your posture is giving 'shrimp that discovered short-form video'.",
    "Even your webcam is bored of watching you scroll.",
    "If doomscrolling burned calories, you'd be a fitness influencer by now.",
    "Put it down. The memes will still be mid in an hour.",
    "Your attention span called. It wants a refund.",
    "The algorithm knows you better than you know yourself, and it's not impressed either.",
    "You opened that app 'for a second' roughly one geological era ago.",
    "Nobody in that feed is thinking about you. Return the favor.",
    "Your future self just filed a formal complaint.",
    "Plot twist: the main character doesn't spend the whole movie staring at a phone.",
    "That's not research. That's a stranger reviewing gas station sushi.",
    "Head down, life on pause. Bold strategy.",
    "Your phone's battery is draining, and so is your potential.",
    "You have the focus of a golden retriever in a park full of squirrels.",
    "Look up. The real world has better graphics.",
    "Wow, a phone. Groundbreaking. Now get back to work.",
]


class RoastBag:
    """Hands out roasts in random order, with no repeats until every one has been used."""

    def __init__(self, roasts: list[str] = ROASTS) -> None:
        self._roasts = list(roasts)
        self._bag: list[str] = []

    def next(self) -> str:
        if not self._bag:
            self._bag = random.sample(self._roasts, len(self._roasts))
        return self._bag.pop()
