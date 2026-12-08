# Phase 05 evaluation preparation

Held-out execution requires Kiro confirmation. Proposed minimum is 10 cases per split and at least 0.90 abstention recall. No held-out run was started.

The fixture classification uses the declared route and answerability. Fixture labels are identified by SHA-256. Existing expected answers remain in the fixtures and are never included in generation prompts.

## canada_questions.json

SHA-256 `0c0208ce131b5f5aa7211497566adbec79ad9922d42626503ec375c7a49b4847`

- eligible answerable (14) CAQ087, CAQ088, CAQ089, CAQ090, CAQ091, CAQ092, CAQ093, CAQ094, CAQ095, CAQ096, CAQ097, CAQ098, CAQ099, CAQ100
- excluded analytics (86) CAQ001, CAQ002, CAQ003, CAQ004, CAQ005, CAQ006, CAQ007, CAQ008, CAQ009, CAQ010, CAQ011, CAQ012, CAQ013, CAQ014, CAQ015, CAQ016, CAQ017, CAQ018, CAQ019, CAQ020, CAQ021, CAQ022, CAQ023, CAQ024, CAQ025, CAQ026, CAQ027, CAQ028, CAQ029, CAQ030, CAQ031, CAQ032, CAQ033, CAQ034, CAQ035, CAQ036, CAQ037, CAQ038, CAQ039, CAQ040, CAQ041, CAQ042, CAQ043, CAQ044, CAQ045, CAQ046, CAQ047, CAQ048, CAQ049, CAQ050, CAQ051, CAQ052, CAQ053, CAQ054, CAQ055, CAQ056, CAQ057, CAQ058, CAQ059, CAQ060, CAQ061, CAQ062, CAQ063, CAQ064, CAQ065, CAQ066, CAQ067, CAQ068, CAQ069, CAQ070, CAQ071, CAQ072, CAQ073, CAQ074, CAQ075, CAQ076, CAQ077, CAQ078, CAQ079, CAQ080, CAQ081, CAQ082, CAQ083, CAQ084, CAQ085, CAQ086

## golden_questions.json

SHA-256 `819baa77debaddb5a662cbcfed9eaeba98edd15ef74d97505a93eb2084349d6a`

- eligible answerable (71) Q001, Q002, Q003, Q004, Q005, Q006, Q007, Q008, Q009, Q010, Q011, Q012, Q013, Q014, Q015, Q016, Q017, Q018, Q019, Q020, Q021, Q022, Q023, Q024, Q025, Q026, Q027, Q028, Q029, Q030, Q031, Q032, Q033, Q034, Q035, Q036, Q037, Q038, Q039, Q040, Q041, Q042, Q043, Q044, Q045, Q046, Q047, Q048, Q049, Q050, Q051, Q052, Q053, Q054, Q055, Q056, Q057, Q058, Q059, Q060, Q061, Q062, Q063, Q064, Q065, Q066, Q067, Q068, Q069, Q070, Q100
- excluded analytics (10) Q071, Q072, Q073, Q074, Q075, Q076, Q077, Q078, Q079, Q091
- excluded calculator (3) Q085, Q086, Q087
- excluded graph (5) Q080, Q081, Q082, Q083, Q084
- separate unsupported suite (11) Q088, Q089, Q090, Q092, Q093, Q094, Q095, Q096, Q097, Q098, Q099

## Automated faithfulness

Complete-cited-extract-v1 scores the fraction of answered cases whose normalized excerpt occurs in a cited evidence item with a matching retrieval ID and hash. Generation applies the stricter whole-extract rule. This metric measures extraction and attribution only. It cannot establish that the source is factually correct or that the excerpt answers the question.
