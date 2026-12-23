# Findings: what helps a first-time reader understand

**Answer:** state the conclusion first, define each term where it first appears, cut material that does not teach, let experts skip the help novices need, and show a worked case. The sources support these directions. They do not support an exact number of ideas per screen, and none of them tested text written by an AI agent.

Sources on first-time reader comprehension and their limits, behind `docs/WRITING.md` "Pages and explanations". Accessed 2026-12-23.

## How to read the evidence

`00-signal-rubric.md` admits repositories, so its gates do not apply to literature. Its anti-goals do (Part G: no unsourced claims, absence is a finding). The bar here:

- Only peer-reviewed papers, Nielsen Norman Group (NN/G), government content guidance and W3C.
- "Abstract" means only the abstract or publisher summary was read, so moderator details and methods are unchecked.
- "Page" means the web page's text was fetched and searched or read.
- Learning studies measure learners studying lessons. Applying them to a PR body or a chat answer is an extrapolation.

## Memory and load

| source | read | what it says | limit |
|---|---|---|---|
| Cowan 2001, Behav Brain Sci 24(1):87-114, https://pubmed.ncbi.nlm.nih.gov/11515286/ | abstract | a central short-term capacity averaging about four chunks | the limit is observed when chunking and rehearsal are blocked. A reader of a page can reread and group, so it does not set a number of ideas per screen |
| Sweller 1988, Cognitive Science 12(2):257-285, https://doi.org/10.1207/s15516709cog1202_4 | abstract | conventional problem solving uses capacity that is then unavailable for learning schemas | a model and experiments on problem solving, not on reading documents |
| Sweller, van Merriënboer, Paas 2019, Educ Psychol Rev 31:261-292, https://doi.org/10.1007/s10648-019-09465-5 | abstract | new information passes through a working memory limited in capacity and duration; those limits disappear for what is already in long-term memory | a theory review by its authors |

## Cutting what does not teach

| source | read | what it says | limit |
|---|---|---|---|
| Mayer, *Multimedia Learning*, coherence principle, https://doi.org/10.1017/CBO9780511811678.007 | publisher summary | people learn better when extraneous material is excluded; median effect d = 0.97 on transfer tests; may matter most with low domain knowledge | the author's own studies, short multimedia lessons |
| Sundararajan and Adesope 2020, Educ Psychol Rev 32:707-734, https://doi.org/10.1007/s10648-020-09522-4 | abstract | interesting but irrelevant "seductive details" can hinder learning; the size varies with format, subject, pacing and question type | the abstract gives no pooled effect size |

## Experts, examples and questions

| source | read | what it says | limit |
|---|---|---|---|
| Kalyuga, Ayres, Chandler, Sweller 2003, Educ Psychol 38(1):23-31, https://doi.org/10.1207/S15326985EP3801_4 | abstract | techniques that help novices can lose effect or harm experienced learners (expertise reversal) | narrative review |
| Tetzlaff et al. 2025, Learning and Instruction 98:102142, https://doi.org/10.1016/j.learninstruc.2025.102142 | abstract | 60 studies, 5,924 participants: novices gain from high assistance (d = 0.505), experts from low (d = −0.428); helping novices matters more than withholding help from experts | less clear for younger students, humanities and language learning |
| Barbieri et al. 2023, Educ Psychol Rev 35:11, https://doi.org/10.1007/s10648-023-09745-1 | abstract | worked examples, g = 0.48 across 55 studies; correct examples beat incorrect or mixed; adding self-explanation prompts lowered the benefit | mathematics only |
| Roediger and Karpicke 2006, Psychol Sci 17(3):249-255, https://doi.org/10.1111/j.1467-9280.2006.01693.x | abstract | testing beat restudying after 2 days and 1 week, but lost at 5 minutes | about later recall, not first-read understanding |
| Richland, Kornell, Kao 2009, J Exp Psychol Appl 15(3):243-257, https://pubmed.ncbi.nlm.nih.gov/19751074/ | abstract | a question asked before reading improved later results even when answered wrongly | one essay topic |
| St. Hilaire, Chan, Ahn 2024, Psychon Bull Rev 31:411-441, https://doi.org/10.3758/s13423-023-02353-8 | abstract | prequestions help the asked material (g = 0.54) and almost nothing else (g = 0.04) | a quiz up front does not lift the whole page, so no rule here asks for one |

## How people read a screen

| source | read | what it says | limit |
|---|---|---|---|
| NN/G 1997, https://www.nngroup.com/articles/how-users-read-on-the-web/ | page | 79% of test users scanned a new page, 16% read word by word | 1997 web users |
| NN/G 2020, https://www.nngroup.com/articles/how-people-read-online/ | page | across eyetracking studies over 13 years, people still scan far more than they read | industry research, not peer reviewed |
| NN/G, https://www.nngroup.com/articles/f-shaped-pattern-reading-web-content/ | page | scanners miss large parts of unformatted text; put the main points in the first two paragraphs and start headings with the words carrying most information | the F shape is one of several scanning patterns |
| NN/G 2018, https://www.nngroup.com/articles/inverted-pyramid/ | page | put the conclusion first; a reader who stops early still has the point; descriptive headings | advice; the page reports no experiment |
| NN/G 2006, https://www.nngroup.com/articles/progressive-disclosure/ | page | show what most readers need first and defer the rest to a clearly labelled second level | written about application interfaces |

## Terms, headings, navigation, numbers

| source | read | what it says | limit |
|---|---|---|---|
| GOV.UK, https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/writing-guidelines/clear-language/ | page | specialist terms are allowed; explain each in plain English at first use | government guidance, no study cited on the page |
| NN/G 2023, https://www.nngroup.com/articles/technical-jargon/ | page | decide by how many readers know the term and how important it is; giving both the plain and technical term worked for experts and others | qualitative testing |
| Digital.gov, https://digital.gov/guides/plain-language/principles | page | write for the specific audience and its existing knowledge | a principle, not a measurement |
| WCAG 2.2 SC 3.1.3 (AAA), https://www.w3.org/WAI/WCAG22/Understanding/unusual-words.html | page | a way to find the definition of jargon and unusual words | |
| WCAG 2.2 SC 2.4.6 (AA), https://www.w3.org/WAI/WCAG22/Understanding/headings-and-labels.html | page | headings and labels describe topic or purpose | does not ask that a heading state a finding |
| WCAG 2.2 SC 2.4.5 (AA), https://www.w3.org/WAI/WCAG22/Understanding/multiple-ways.html | page | more than one way to locate a page within a set; a table of contents is named as helpful | about sets of pages, not sections of one page |
| Zipkin et al. 2014, Ann Intern Med 161(4):270-280, https://pubmed.ncbi.nlm.nih.gov/25133362/ | abstract | icon arrays and bar graphs improved understanding of risk numbers; absolute risks beat relative | health probabilities only; most studies small |

## What each rule rests on

| rule in `docs/WRITING.md` | support | our own part |
|---|---|---|
| verdict in the first sentence and screen | inverted pyramid, F-shaped scanning | none |
| headings state the finding | scanners read headings; NN/G asks for information-carrying words | "finding" rather than "topic" is our choice |
| define a term at first use | GOV.UK, NN/G jargon, WCAG 3.1.3 | none |
| about four new ideas per screen | Cowan's four chunks | the per-screen budget is a heuristic, not a measured threshold |
| a number gets a comparison or picture | Zipkin, for risk numbers | extending it to all numbers |
| one worked example with a named case | Barbieri (mathematics) | naming the case; use outside mathematics |
| visuals must teach | coherence principle, seductive details | none |
| end with the ask and what was not verified | none | `SOURCE: original` |
| navigation on long pages | WCAG 2.4.5 by analogy | the in-page use |
| detail for experts in a second layer | expertise reversal, progressive disclosure | applying both to documents |

## Not verified or left out

- CDC pages on numbers and the Clear Communication Index refused automated fetches, so nothing here rests on them.
- The pooled effect size for seductive details and the Mayer signaling principle's figures were not confirmed; both are omitted.
- No source was found for a fixed number of new ideas per screen.
- No source found here tests comprehension of AI-written text. `100x prompt-bench` or a reader test would be needed to show these rules help.
- Testing and pretesting effects are recorded above and produce no rule: a written page has no later recall test.
