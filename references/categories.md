# Expense Categories

Use these defaults unless the user or local reimbursement policy says otherwise.

| Category | Include |
| --- | --- |
| `travel` | Flights, high-speed rail, trains, long-distance transport |
| `local-transport` | Ride-hailing invoices, ride itineraries, taxis, metro, bus, highway/toll fees |
| `meal-allowance` | Per-day meal allowance calculated only as rate times trip days, such as `100*3=300`; meal or catering invoice amounts do not belong here |
| `lodging` | Hotel and accommodation invoices |
| `other` | Meal/catering invoices, fixed-amount meal receipts, substitute receipts, office supplies, equipment, consumables, or other policy-boundary receipts |
| `pending-paper-or-extra-materials` | Paper receipts, offline tickets, unscanned invoices, handwritten notes, missing pages, or other outside-folder materials whose amount, category, or inclusion status is not yet confirmed |
| `unknown` | Files that need human review |

For ride-hailing, include both invoice and itinerary. For ZIP invoices, keep archive members traceable in manifests.

Ask about paper or extra materials during intake. If the user confirms they should be counted before scanning, put them in the relevant category total and mark them as paper/offline evidence pending scan. For example, taxi paper receipts belong in `local-transport`, and fixed-amount meal invoices belong in `other`. If meal/catering invoices are only substitute or supporting receipts, place them at the end and exclude their amounts from the reimbursement total. If category, amount, or inclusion is not confirmed, keep them in `pending-paper-or-extra-materials` rather than silently excluding them from the reimbursement logic.
