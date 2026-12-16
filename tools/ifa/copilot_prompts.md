# Copilot prompts for the IFA transition pack

Open the file named in each section on your own machine and paste the prompt into M365 Copilot in that app.
**The numbers come from the script (`ifa_transition.ps1`); Copilot only writes words around them.** If an answer shows a number that is not in the file, it is wrong: do not use it.
`ifa_transition.xlsx`, `ifa_transition.pdf` and `ifa_people\*.pdf` hold names and sales: your screen only, never sent anywhere. Only `ifa_summary_masked.csv` can be sent.
Opportunity is one estimate (the Notes sheet says which, CRBG by default): CRBG and EQH are two estimates of the same market, so Copilot must never add them. Dollars in the workbook are whole dollars.

## Excel: `ifa_transition.xlsx` (tables Summary and ZIP_changes)

Who loses the most:
> Using only the Summary table, who loses the most? List the 10 people with the lowest "Opportunity net ($)": Person, ZIPs lost, Opportunity lost ($), Sales lost ($), Opportunity net ($). Then the 10 with the highest net. Do not estimate anything that is not in the table.

A net-loss list:
> From the Summary table, list every person whose "Opportunity net ($)" is below zero, largest loss first, with Person, ZIPs kept, ZIPs gained, ZIPs lost, Opportunity net ($) and Sales net ($). Show the count and the total at the end. Where "Has page" is No, say so in a last column.

Checks that the totals tie:
> Check the workbook and show every difference, change nothing. (1) For each person in Summary: ZIPs kept + ZIPs lost = ZIPs current, and ZIPs kept + ZIPs gained = ZIPs new. (2) The same for Opportunity ($) and Sales ($): kept + lost = current total, kept + gained = new total. (3) Count the ZIP_changes rows per Person and Status and compare with the Summary counts. (4) Sum Opportunity ($) and Sales ($) of ZIP_changes per Person and Status and compare with Summary. (5) Total gained and total lost over all people need not be equal (a ZIP can be lost to no one or gained from no one): report both totals and the difference. List any person that fails (1) to (4).

## Word: a transition note per person

Paste one person's Summary row (header row and that row) under the prompt.
> Write one paragraph (about 80 words, plain words, no bullets) for this wholesaler about the IFA territory change, using only the numbers in the row below: ZIPs kept, gained and lost, the opportunity kept, gained, lost and net, and the sales kept, gained and lost. Say what they keep, what they gain, what they lose and the net effect on opportunity. Opportunity is one estimate: do not mention the other. Do not add, round differently, predict or invent anything. If a number is blank, write "numbers not loaded" for it. Do not name anyone else.

## PowerPoint: `ifa_transition.pdf`

> Make a deck from this PDF. Slide 1: title "IFA territory transition". Slide 2: the summary table of the cover page, only the 10 people with the largest net loss and the 10 with the largest net gain in opportunity. Then one slide per person page, in the PDF's order: the person's name and new source as the title, the map picture, and the numbers table (ZIPs, opportunity, sales for kept, gained, lost, net, current and new total) copied exactly as printed. Keep the Corebridge look (Arial, Violet and Dark Violet, the map colours as they are). Do not change or add any number. Keep the footer note about the opportunity estimate on every slide.
