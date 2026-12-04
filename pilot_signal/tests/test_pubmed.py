"""PubMed linkage (s29_pubmed.py): XML parsing, the results-like rule, and the committed adjudication."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import s29_pubmed as S  # noqa: E402

XML = """<PubmedArticleSet>
<PubmedArticle><MedlineCitation><PMID Version="1">111</PMID><Article>
 <Journal><Title>Journal</Title><ISOAbbreviation>J Abbr</ISOAbbreviation>
  <JournalIssue><PubDate><Year>2024</Year><Month>Jun</Month></PubDate></JournalIssue></Journal>
 <ArticleTitle>Drug X in <i>advanced</i> tumours: a phase 2 trial</ArticleTitle>
 <Abstract><AbstractText>The objective response rate was 20% (NCT 01234567).</AbstractText></Abstract>
 <DataBankList><DataBank><DataBankName>ClinicalTrials.gov</DataBankName>
  <AccessionNumberList><AccessionNumber>NCT07654321</AccessionNumber></AccessionNumberList></DataBank></DataBankList>
 <PublicationTypeList><PublicationType>Clinical Trial, Phase II</PublicationType></PublicationTypeList>
 <ArticleDate DateType="Electronic"><Year>2024</Year><Month>03</Month><Day>29</Day></ArticleDate>
</Article></MedlineCitation>
<PubmedData><History>
 <PubMedPubDate PubStatus="received"><Year>2024</Year><Month>1</Month><Day>2</Day></PubMedPubDate>
 <PubMedPubDate PubStatus="entrez"><Year>2025</Year><Month>6</Month><Day>2</Day></PubMedPubDate>
</History></PubmedData></PubmedArticle>
<PubmedArticle><MedlineCitation><PMID Version="1">222</PMID><Article>
 <Journal><Title>Old</Title><JournalIssue><PubDate><MedlineDate>2015 Mar-Apr</MedlineDate></PubDate></JournalIssue></Journal>
 <ArticleTitle>Rationale and design of a trial of drug Y</ArticleTitle>
 <PublicationTypeList><PublicationType>Journal Article</PublicationType></PublicationTypeList>
</Article></MedlineCitation></PubmedArticle>
</PubmedArticleSet>"""


def parsed():
    return [S.parse_article(a) for a in ET.fromstring(XML).findall("PubmedArticle")]


def test_parse_fields_and_epub_date():
    a = parsed()[0]
    assert a["title"] == "Drug X in advanced tumours: a phase 2 trial" and a["journal"] == "J Abbr"
    assert (a["first_public"], a["date_source"]) == ("2024-03-29", "epub")      # earlier than the PubMed entry; "received" is not public
    assert a["databank_ncts"] == "NCT07654321" and a["text_ncts"] == "NCT01234567"  # "NCT 01234567" normalised
    assert a["mentions_response"] is True and a["has_abstract"] is True


def test_issue_date_fallback():
    b = parsed()[1]
    assert (b["first_public"], b["date_source"]) == ("2015-03-01", "issue") and b["mentions_response"] is False


def test_rule():
    a, b = parsed()
    assert S.is_candidate("NCT07654321", "", a) and S.is_candidate("NCT01234567", "", a)   # tied via DataBank or text
    assert not S.is_candidate("NCT09999999", "BACKGROUND", a)                              # a background citation alone is not a tie
    assert S.is_candidate("NCT09999999", "DERIVED", a)
    assert not S.is_candidate("NCT09999999", "RESULT", b)                                  # protocol-type title
    assert not S.is_candidate("NCT07654321", "", a | {"pub_types": "Review"})
    assert S.is_results_like("NCT07654321", "", a) and not S.is_results_like("NCT07654321", "", a | {"mentions_response": False})


def test_committed_tables_hold_no_abstract_text():
    A = pd.read_csv(ROOT / "data/pubmed_articles.tsv", sep="\t", nrows=5)
    assert list(A.columns) == ["pmid", "title", "journal", "first_public", "date_source", "pub_types", "databank_ncts", "text_ncts",
                               "has_abstract", "mentions_response"]


def test_adjudication_covers_every_candidate_that_moves_the_split():
    M = S.linked_articles()
    res_post = S.results_posted(S.all_records(full=False), S.trial_sets()["later"])
    strict, moved, J = S.public_split(M, res_post)            # raises if a candidate was not adjudicated
    assert (strict <= res_post).all() and moved.verdict.isin(S.YES).all()
    assert (moved.first_public < S.CUT).all() and (res_post[moved.nct] >= S.CUT).all()
