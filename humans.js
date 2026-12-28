db.getSiblingDB("repairs").calls.find(
  {human: true}, {_id: 0, run: 1, customer: 1, reason: 1, suppress: 1}
)
