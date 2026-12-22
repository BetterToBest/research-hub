# Cannabis evidence search: protocol (written before results were read)

Purpose: give the drug policy paper (section 5.7) a repeatable, condition-by-condition summary of the best-available reviews of cannabis and cannabinoids, including null and unfavorable findings.

- Source: PubMed (E-utilities), run by `tools/cannabis_review_search.py`; results in `search-results.json`.
- Agent terms: cannabis, cannabinoids, cannabidiol, dronabinol, nabilone, nabiximols, marijuana (title or abstract).
- Design filter: publication type systematic review or meta-analysis (or those words in the title). Dates 2018 to 2026. Must have an abstract.
- Conditions (fixed in advance): chronic pain; opioid use and prescribing; epilepsy; nausea and vomiting; multiple sclerosis and spasticity; anxiety; depression; PTSD; psychosis (harm); cannabis use disorder (harm); driving and cognition (harm); sleep; cancer; inflammatory bowel disease.
- Selection rule: for each condition, the three most recent matching records by publication date. No selection by result. A selected record that is not a review of cannabis or cannabinoids in humans is marked and skipped, not replaced.
- Reading: abstracts only (E-utilities returns abstracts). No paper was read in full for this step. Conclusions in the paper are limited to what the abstracts state.
- Limits: the three most recent can miss better or older reviews; abstracts can overstate; PubMed's publication types are imperfect; review quality was not rated; overlapping reviews include the same trials.
- Unfavorable and null findings are reported with equal weight.
