# RepoSitter external user retry, 19 December 2026

Samuel ran the hosted RepoSitter demo as an outside user on 19 December 2026, no sign in and no GitHub writes. Five openminion issues 1295, 1294, 1293, 1292 and 1290 all returned bug in about six seconds each, requests abacab111ea747c3, 1b939832b67d4903, 30c976441fb94956, fe536d836b3640be and f3b8f70d6a134a91.

Issue 1290 rerun with wait for Portal completion returned bug in 80.782 seconds, request 81b6a41ed52747ee, Portal completion not achieved. Closed loop issue 1295 returned consensus bug in 15.918 seconds, request de9fe2155bd44404, Gemini vote counted and Portal vote not counted.

Honest limit: all seven live submissions worked end to end and every result was carried by Gemini. Portal achieved no completion and no counted vote in this retry. Earlier landed Portal completion and counted quorum vote remain separate dated records.
