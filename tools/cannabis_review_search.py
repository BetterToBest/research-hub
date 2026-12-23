#!/usr/bin/env python3
"""Repeatable PubMed search for systematic reviews and meta-analyses on cannabis and cannabinoids, by condition.
Protocol (fixed before any result was read) is in data/cannabis-evidence/protocol.md.
Usage: python3 tools/cannabis_review_search.py   (needs eutils.ncbi.nlm.nih.gov; writes data/cannabis-evidence/*.json)"""
import json, time, urllib.request, urllib.parse, re, pathlib, xml.etree.ElementTree as ET, datetime
OUT = pathlib.Path(__file__).resolve().parent.parent / 'data' / 'cannabis-evidence'
BASE = 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
import sys
V2 = '--v1' not in sys.argv   # amendment 1 (Dec 22, 2026): cannabis terms must be in the title
TERMS = ['cannabis','cannabinoids','cannabinoid','cannabidiol','dronabinol','nabilone','nabiximols','marijuana']
TAG = 'ti' if V2 else 'tiab'
AGENT = '(' + ' OR '.join(f'{t}[{TAG}]' for t in TERMS) + ')'
DESIGN = '(systematic review[pt] OR meta-analysis[pt] OR systematic review[ti] OR meta-analysis[ti])'
DATES = '("2018/01/01"[dp] : "2026/12/31"[dp])'
CONDITIONS = {  # fixed in advance
 'chronic pain': '(chronic pain[tiab] OR neuropathic pain[tiab])',
 'opioid use and prescribing': '(opioid*[tiab])',
 'epilepsy': '(epilep*[tiab] OR seizure*[tiab])',
 'nausea and vomiting': '(nausea[tiab] OR vomiting[tiab])',
 'multiple sclerosis': '(multiple sclerosis[tiab] OR spasticity[tiab])',
 'anxiety': '(anxiety[tiab])',
 'depression': '(depress*[tiab])',
 'PTSD': '(post-traumatic[tiab] OR PTSD[tiab])',
 'psychosis (harm)': '(psychosis[tiab] OR schizophrenia[tiab])',
 'cannabis use disorder (harm)': '(cannabis use disorder[tiab] OR dependence[tiab])',
 'driving and cognition (harm)': '(driving[tiab] OR cognit*[tiab] OR crash*[tiab])',
 'sleep': '(sleep[tiab] OR insomnia[tiab])',
 'cancer': '(cancer[tiab] OR oncolog*[tiab])',
 'inflammatory bowel disease': '(inflammatory bowel[tiab] OR Crohn*[tiab] OR ulcerative colitis[tiab])'}
PER = 3
def get(path, **p):
    url = BASE + path + '?' + urllib.parse.urlencode(p)
    for k in range(6):
        try:
            time.sleep(0.4)
            return urllib.request.urlopen(url, timeout=60).read()
        except Exception as e:
            time.sleep(2 + 2*k)
    raise RuntimeError(url)
def search(q, n):
    r = json.loads(get('esearch.fcgi', db='pubmed', term=q, retmax=n, sort='pub_date', retmode='json'))['esearchresult']
    return int(r['count']), r['idlist']
def fetch(ids):
    root = ET.fromstring(get('efetch.fcgi', db='pubmed', id=','.join(ids), retmode='xml'))
    out = []
    for a in root.findall('.//PubmedArticle'):
        pm = a.findtext('.//PMID')
        title = ''.join(a.find('.//ArticleTitle').itertext())
        ab = ' '.join(''.join(x.itertext()) if x.get('Label') is None else x.get('Label') + ': ' + ''.join(x.itertext()) for x in a.findall('.//Abstract/AbstractText'))
        j = a.findtext('.//Journal/Title'); y = a.findtext('.//PubDate/Year') or (a.findtext('.//PubDate/MedlineDate') or '')[:4]
        au = [x.findtext('LastName') for x in a.findall('.//Author')][:3]
        doi = next((x.text for x in a.findall('.//ArticleId') if x.get('IdType') == 'doi'), '')
        pt = [x.text for x in a.findall('.//PublicationType')]
        out.append({'pmid': pm, 'title': title, 'journal': j, 'year': y, 'authors': au, 'doi': doi, 'types': pt, 'abstract': ab})
    return out
if '--amend2' in sys.argv:   # amendment 2: title-focused terms, five records, five topics (see protocol.md)
    A2 = {'opioid use': '(opioid*[ti] OR overdose[ti] OR analgesic*[ti])',
          'chemotherapy nausea': '(nausea[ti] OR vomiting[ti] OR emesis[ti] OR antiemetic*[ti])',
          'cannabis use disorder risk': '(dependence[ti] OR addiction[ti] OR "use disorder"[ti] OR "problematic use"[ti] OR risk[ti])',
          'psychosis risk': '(psychosis[ti] OR psychotic[ti] OR schizophrenia[ti])',
          'driving': '(driving[ti] OR "motor vehicle"[ti] OR crash*[ti] OR collision*[ti])'}
    out = {'run_date': datetime.date.today().isoformat(), 'conditions': {}}
    for name, cq in A2.items():
        q = f'{AGENT} AND {DESIGN} AND {DATES} AND {cq} AND hasabstract'
        n, ids = search(q, 5)
        out['conditions'][name] = {'query': q, 'matching_records': n, 'selected': fetch(ids) if ids else []}
    (OUT / 'search-results-amendment2.json').write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n')
    print({k: v['matching_records'] for k, v in out['conditions'].items()}); sys.exit(0)
res = {'run_date': datetime.date.today().isoformat(), 'base_query': f'{AGENT} AND {DESIGN} AND {DATES}', 'conditions': {}}
res['total_reviews_2018_2026'] = search(res['base_query'], 1)[0]
for name, cq in CONDITIONS.items():
    q = f'{AGENT} AND {DESIGN} AND {DATES} AND {cq} AND hasabstract'
    n, ids = search(q, PER)
    res['conditions'][name] = {'query': q, 'matching_records': n, 'selected': fetch(ids) if ids else []}
(OUT / ('search-results.json' if V2 else 'search-results-v1.json')).write_text(json.dumps(res, indent=1, ensure_ascii=False) + '\n')
print(res['total_reviews_2018_2026'], {k: v['matching_records'] for k, v in res['conditions'].items()})
