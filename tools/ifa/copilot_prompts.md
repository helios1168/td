# Copilot prompts for the IFA transition pack

Open the file named in each section on your own machine and paste the prompt into M365 Copilot in that app.
**The numbers come from the script (`ifa_transition.ps1`); Copilot only writes words around them.** If an answer shows a number that is not in the file, it is wrong: do not use it.
`ifa_transition.xlsx`, `ifa_transition.pdf` and `ifa_people\*.pdf` hold names and sales: your screen only, never sent anywhere. Only `ifa_summary_masked.csv` can be sent.
Opportunity is one estimate (the Notes sheet says which, CRBG by default): CRBG and EQH are two estimates of the same market, so Copilot must never add them. Dollars in the workbook are whole dollars.
Rows are chosen by DIST_CH only (owner, 2026-12-16: "ok lets stick with dist_ch and implement"): IFA = DIST_CH IFA, IFA/IMO = DIST_CH IFA/IMO or IMO (owner: "just label IFA as "IFA" and IMO as "IFA/IMO""). **IFA/IMO applies to sales only** (owner, 2026-12-16: "the ifa/imo piece only applies to sales breakouts"): every sales column has three versions, `IFA`, `IFA/IMO` and the total (no label), IFA + IFA/IMO = the total, and opportunity is one column. FI/IMO is not in the pack.
**A ZIP held today by two people is in both people's rows** (the whole book moves with the ZIP): `Holders today` on ZIP_changes says how many people hold it (0, 1 or 2), so a sum across people must divide by it or filter it to 1; the Notes sheet and the reconciliation page of the PDF show that line. Never add a total across people without saying so.

## Excel: `ifa_transition.xlsx` (tables Summary and ZIP_changes)

Who loses the most:
> Using only the Summary table, who loses the most? List the 10 people with the lowest "Opportunity net ($)": Person, ZIPs lost, "Opportunity lost ($)", "Sales lost ($)", "Opportunity net ($)". Then the 10 with the highest net. Do not estimate anything that is not in the table.

A net-loss list:
> From the Summary table, list every person whose "Opportunity net ($)" is below zero, largest loss first, with Person, ZIPs kept, ZIPs gained, ZIPs lost, Opportunity net ($) and Sales net ($). Show the count and the total at the end. Where "Has page" is No, say so in a last column.

Checks that the totals tie:
> Check the workbook and show every difference, change nothing. (1) For each person in Summary: ZIPs kept + ZIPs lost = ZIPs current, and ZIPs kept + ZIPs gained = ZIPs new. (2) The same for Opportunity ($) and Sales ($): kept + lost = current total, kept + gained = new total. (3) Count the ZIP_changes rows per Person and Status and compare with the Summary counts. (4) Sum Opportunity ($) and Sales ($) of ZIP_changes per Person and Status and compare with Summary. (5) Total gained and total lost over all people need not be equal (a ZIP can be lost to no one or gained from no one): report both totals and the difference. (6) A ZIP with Holders today 2 is in two people's rows: for the rows with Status KEPT or LOST, sum Sales ($) and Opportunity ($) divided by Holders today (every held ZIP once) and without dividing, and show the difference. List any person that fails (1) to (4).

IFA/IMO changes (sales only):
> Using only the Summary table, show the IFA/IMO part of the change in sales. List every person whose "Sales net IFA/IMO ($)" is not zero, largest absolute "Sales net IFA/IMO ($)" first, with Person, ZIPs gained, ZIPs lost, "Opportunity net ($)", "Sales net IFA ($)", "Sales net IFA/IMO ($)" and "Sales net ($)". Add a last row with the totals of each column. Check on every row that Sales IFA + IFA/IMO equals the total and list any row where it does not. Opportunity has no IFA/IMO part: do not split it. Do not estimate anything that is not in the table.

IFA/IMO by ZIP:
> From the ZIP_changes table, list the 20 ZIPs with the largest "Sales IFA/IMO ($)" among the rows with Status GAINED or LOST: Person, Status, ZIP, State, Counterpart, Holders today, "Sales IFA/IMO ($)" and "Sales ($)". Then give, per Status, the total of "Sales IFA/IMO ($)" and of "Sales ($)", and say that a ZIP with Holders today 2 is in two people's rows. Use only the table.

## Word: a transition note per person

Paste one person's Summary row (header row and that row) under the prompt.
> Write one paragraph (about 80 words, plain words, no bullets) for this wholesaler about the IFA territory change, using only the numbers in the row below: ZIPs kept, gained and lost, the opportunity kept, gained, lost and net (one number each), and the sales kept, gained and lost, each as IFA, IFA/IMO and total. Say what they keep, what they gain, what they lose and the net effect on opportunity, and in one more sentence the IFA/IMO part of the net change in sales (opportunity has no IFA/IMO part). Opportunity is one estimate: do not mention the other. Do not add, round differently, predict or invent anything. If a number is blank, write "numbers not loaded" for it. Do not name anyone else.

## PowerPoint: `ifa_transition.pdf`

> Make a deck from this PDF. Slide 1: title "IFA territory transition". Slide 2: the summary table of the cover page (one net opportunity column, and the IFA, IFA/IMO and Total net columns of the sales), only the 10 people with the largest net loss and the 10 with the largest net gain in opportunity. Then one slide per person page, in the PDF's order: the person's name and new source as the title, the map picture, and the numbers table (ZIPs, Opp $MM, then Sales as IFA, IFA/IMO and Total, for kept, gained, lost, net, current and new total) copied exactly as printed. Keep the Corebridge look (Arial, Violet and Dark Violet, the map colours as they are). Do not change or add any number. Keep the footer note (the opportunity estimate and what IFA and IFA/IMO mean) on every slide. Add the reconciliation page of the cover as a slide after the summary, unchanged.
