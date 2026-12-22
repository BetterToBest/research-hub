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

## Amendment 1 (Dec 22, 2026, after reading the first results)
The first run (kept as `search-results-v1.json`; run with `--v1`) matched cannabis terms anywhere in title or abstract. For most conditions the three most recent records were not about cannabis for that condition (for example reviews of gabapentin, varenicline, and psychosocial interventions that mention cannabis in passing), so the rule returned little on target. Change: the cannabis term must be in the title. Everything else is unchanged, including the three-most-recent rule and the skip-without-replacement rule. The change was made after reading titles and conclusions of the first results, so it is a post-hoc amendment; it was made for relevance, not to favor any finding, and both result files are kept.

## Amendment 2 (Dec 22, 2026, written before the second-pass results were read)
Reason: after amendment 1, five topics still had no on-target review among the three most recent records (opioid use, chemotherapy nausea, cannabis use disorder risk, psychosis risk, driving). The cause is the search terms (condition words only in abstracts) and the three-record rule, not an absence of reviews: a broader query found 187 reviews that also mention opioids.
Change, for these five topics only: the topic term must also be in the title, and the five (not three) most recent records are taken. Fixed in advance:
- Opioid: opioid*[ti] OR overdose[ti] OR analgesic*[ti]
- Chemotherapy nausea: nausea[ti] OR vomiting[ti] OR emesis[ti] OR antiemetic*[ti]
- Cannabis use disorder risk: dependence[ti] OR addiction[ti] OR "use disorder"[ti] OR "problematic use"[ti] OR "risk"[ti]
- Psychosis risk: psychosis[ti] OR psychotic[ti] OR schizophrenia[ti]
- Driving: driving[ti] OR "motor vehicle"[ti] OR crash*[ti] OR collision*[ti]
All still require the cannabis term in the title and a review design, 2018 to 2026, with an abstract. Additional skip rule for the two harm topics: reviews of treatments for cannabis use disorder are skipped, because the question is the risk of use. Results are reported whichever way they point. Results file: `search-results-amendment2.json`; script mode `--amend2`.
