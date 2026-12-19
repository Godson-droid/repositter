# Testnet anchor for the closed loop evidence chain

RepoSitter is a Cortensor Hackathon #5 entry. This anchor is a public
testnet timestamp only. It is not mainnet, not Aevum, and carries no
prize, token or user claim.

- Chain: Nervos CKB testnet (Pudge)
- Transaction: 0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa
- Explorer: https://testnet.explorer.nervos.org/transaction/0x32ca7aacfe98fae2a3bdeca671d6a875cc22b9fdcd910075833865eba2bfbbfa
- Status: committed, block 23435046
- Anchor address: ckt1qzda0cr08m85hc8jlnfp3zer7xulejywt49kt2rr0vthywaa50xwsqvrdv3cyjmezp5mxghacleggg7f04epyhgkssj9f
- Cell data payload: RepoSitter closed loop evidence chain head
  5a75f8c88a887f554ebc3828380b36e047cd3c7898309afaf64a2aa5a0898fc1
  proof file sha256
  9603ec45e018c7544f8817d5d723a9093b4a7867c8f72f2f207ea55a2b176799
  Cortensor Hackathon 5 testnet anchor not mainnet not Aevum
- Proof file: runs/moat-closed-loop/proof.json
- Recompute: repositter.moat.verify_chain over the nine stages gives
  the same evidence chain head. Editing any stage claim breaks it.

The disposable testnet key stays local and is never printed. Faucet
testnet CKB funded the anchor cell; no real funds were used.
