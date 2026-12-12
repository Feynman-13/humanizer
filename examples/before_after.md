# Recorded example

Command (reproducible):

```bash
python -m humanizer examples/sample_input.txt --seed 7 --intensity 0.85
```

## Before — 86 words, risk 50.0

> Additionally, it is important to note that the rapid advancement of
> artificial intelligence has fundamentally changed the way organizations
> approach everyday operations. Furthermore, companies must leverage robust
> data pipelines in order to navigate the complexities of an increasingly
> competitive landscape. However, the implementation of these systems is not
> without significant challenges, and it is crucial that teams carefully
> consider the potential implications for their workforce. In conclusion, a
> comprehensive strategy that combines technology with human oversight is
> essential for sustained success in this ever-evolving environment.

## After — risk 10.4, perplexity 0.75 -> 1.00, burstiness 0.16 -> 0.75

> What's more, it's worth noting that the rapid advancement of artificial
> intelligence has fundamentally changed the way organizations approach
> everyday operations — And on top of that, companies must lean on reliable
> data pipelines so you can work your way through an increasingly competitive
> landscape — Though, the implementation of these systems isn't without real
> challenges. And it is central that teams carefully consider the potential
> implications for their workforce. So, bottom line, a wide-ranging strategy
> that combines technology with human oversight is key for sustained success
> in this ever-evolving environment.

## Edit ledger

```
contractions=1  lexical=13  punctuation=2  rhythm=2  voice=0
elapsed: ~8 ms (single pass, 5 candidates, Python 3.12)
```

## Simulated detector estimates (after)

```
GPTZero-style   13.4%   low
Winston-style   10.3%   low
Turnitin-style  19.1%   low
```

These are local heuristic profiles in `humanizer/detector.py`, not calls to the
named services. They are included to show the direction of the score change,
not to claim a particular evasion rate.
