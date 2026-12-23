<!-- source: code-review.pdf (a picture, summarised by hand); idea of the pyramid: Gunnar Morling -->

# Code review: where to spend the time

Look hardest at what is expensive to change later. From most to least important:

1. **API semantics:** is the interface as small as possible, consistent, hard to misuse, and free of breaking changes?
2. **Implementation semantics:** does it meet the requirement, and is it correct, safe, fast enough and no more complex than needed?
3. **Documentation:** are new features, settings and limits explained where a user looks for them?
4. **Tests:** are they green, do they cover the change and its edge cases? Let CI run them.
5. **Code style:** leave formatting and naming to a formatter and linter; do not spend review time on it.

Automate 4 and 5, use people for 1 to 3.
