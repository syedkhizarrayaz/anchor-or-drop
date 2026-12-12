"""Scenario bank for the synthetic generator.

Six scenarios per Basel Level-1 event type (42 in total). Each scenario gives
several "what happened" clauses, several root-cause noun phrases and the
business lines where it can plausibly occur. The last two scenarios of every
event type are held out: they never appear in the training split, so the
supervised baseline is tested on scenarios it has not seen.

Vocabulary is deliberately shared across event types (payments, invoices,
systems, customers, staff) so that single keywords do not give the label away.
"""
from dataclasses import dataclass
from typing import List

ALL = ["Corporate Finance", "Trading and Sales", "Retail Banking", "Commercial Banking",
       "Payment and Settlement", "Agency Services", "Asset Management", "Retail Brokerage"]
RETAIL = ["Retail Banking"]
PAY = ["Payment and Settlement", "Retail Banking", "Commercial Banking"]
MARKETS = ["Trading and Sales", "Asset Management", "Retail Brokerage", "Corporate Finance"]
LENDING = ["Retail Banking", "Commercial Banking"]
INVEST = ["Asset Management", "Retail Brokerage", "Retail Banking", "Agency Services"]


@dataclass
class Scenario:
    sid: str
    event_type: str
    lines: List[str]
    what: List[str]
    causes: List[str]
    holdout: bool = False


IF = "Internal Fraud"
EF = "External Fraud"
EPWS = "Employment Practices and Workplace Safety"
CPBP = "Clients, Products and Business Practices"
DPA = "Damage to Physical Assets"
BDSF = "Business Disruption and System Failures"
EDPM = "Execution, Delivery and Process Management"

SCENARIOS = [
    # ---------------- Internal Fraud ----------------
    Scenario("IF-1", IF, RETAIL + ["Agency Services"], [
        "a staff member withdrew funds from several dormant customer accounts without authorisation",
        "an employee moved balances out of inactive accounts into an account under his own control",
        "money was taken from dormant accounts by a member of staff over a number of weeks",
    ], [
        "missing dual control over dormant account reactivation",
        "an employee abusing his access to inactive accounts",
        "weak supervision of account maintenance by staff",
    ]),
    Scenario("IF-2", IF, MARKETS, [
        "a trader concealed losing positions by booking fictitious offsetting trades",
        "a dealer exceeded position limits and hid the breach with false entries",
        "unauthorised positions were built up by a trader and mismarked at month end",
    ], [
        "deliberate mismarking of positions by the trader",
        "a dealer overriding limit controls with false bookings",
        "lack of independent price verification on the desk",
    ]),
    Scenario("IF-3", IF, LENDING, [
        "a relationship officer approved loans to borrowers that did not exist",
        "fictitious loan accounts were opened by a credit officer and the proceeds diverted",
        "an officer disbursed facilities against fabricated files in return for kickbacks",
    ], [
        "collusion between the credit officer and an outside agent",
        "an officer bypassing credit approval with fabricated files",
        "no independent verification of borrower identity before disbursement",
    ]),
    Scenario("IF-4", IF, ALL, [
        "an employee submitted invoices from a shell vendor he had set up himself",
        "payments were released to a supplier that turned out to be owned by a staff member",
        "a manager approved a series of inflated invoices from a vendor linked to his family",
    ], [
        "a staff member creating and approving his own vendor",
        "missing segregation of duties in vendor onboarding",
        "an undeclared conflict of interest of the approving manager",
    ]),
    Scenario("IF-5", IF, RETAIL + ["Payment and Settlement"], [
        "cash was found short after an employee responsible for vault custody removed notes over time",
        "a custodian took cash during ATM replenishment and falsified the count sheets",
        "a shortage was traced to a cashier who had been removing cash from the teller drawer",
    ], [
        "theft of cash by the custodian",
        "falsified count sheets prepared by the employee",
        "surprise cash counts not being carried out",
    ], holdout=True),
    Scenario("IF-6", IF, PAY, [
        "an operations clerk changed beneficiary details on outgoing payments to an account he controlled",
        "a staff member altered standing payment instructions and redirected customer transfers",
        "outgoing transfers were re-routed by an employee who edited the beneficiary records",
    ], [
        "an insider editing beneficiary records without a second approver",
        "maker and checker rights held by the same employee",
        "deliberate alteration of payment instructions by a clerk",
    ], holdout=True),

    # ---------------- External Fraud ----------------
    Scenario("EF-1", EF, RETAIL + ["Retail Brokerage"], [
        "several customers had their online accounts taken over after responding to phishing messages",
        "fraudsters logged in to customer accounts with stolen credentials and transferred funds out",
        "customer accounts were emptied by outsiders who had obtained one-time passwords through fake calls",
    ], [
        "a phishing campaign run by an outside group",
        "stolen customer credentials used by fraudsters",
        "social engineering of customers by third parties",
    ]),
    Scenario("EF-2", EF, RETAIL, [
        "cloned cards were used to withdraw cash from customer accounts at overseas ATMs",
        "skimming devices fitted by criminals captured card data that was later used for withdrawals",
        "counterfeit cards made from skimmed data were used for purchases and cash withdrawals",
    ], [
        "a skimming device installed by criminals on an ATM",
        "card data stolen by an organised gang",
        "counterfeit cards produced by outsiders",
    ]),
    Scenario("EF-3", EF, RETAIL + ["Commercial Banking", "Payment and Settlement"], [
        "forged cheques drawn on a corporate customer account were presented and paid",
        "a cheque with a forged signature was cleared against a customer account",
        "altered cheques were deposited by an unknown party and the funds withdrawn the same day",
    ], [
        "a forged signature made by an unknown third party",
        "cheque forgery by an outside party",
        "altered cheques presented by a fraudster",
    ]),
    Scenario("EF-4", EF, PAY, [
        "a payment was sent to a fraudster after an email pretending to be from a supplier asked for new bank details",
        "an outsider impersonating a supplier of the customer by email had invoices paid to a fraudulent account",
        "funds were transferred on the strength of a spoofed email from a party posing as a corporate customer",
    ], [
        "a spoofed email sent by an external fraudster",
        "impersonation of a supplier by an outside party",
        "a business email compromise carried out by a third party",
    ]),
    Scenario("EF-5", EF, LENDING, [
        "an applicant obtained a loan using forged income documents and then disappeared",
        "a facility was drawn down by a borrower who had supplied fake financial statements",
        "loans were granted to applicants who used stolen identities and forged papers",
    ], [
        "forged documents submitted by the applicant",
        "identity theft by an external applicant",
        "fake financial statements supplied by the borrower",
    ], holdout=True),
    Scenario("EF-6", EF, RETAIL + ["Payment and Settlement"], [
        "hackers broke into the payment switch from outside and issued fraudulent transfer messages",
        "an external intrusion into the ATM network allowed criminals to trigger unauthorised cash-outs",
        "attackers gained remote access to a server and sent out fraudulent payment orders",
    ], [
        "a cyber intrusion by an outside group",
        "malware planted by external attackers",
        "remote access obtained by hackers",
    ], holdout=True),

    # ------- Employment Practices and Workplace Safety -------
    Scenario("EPWS-1", EPWS, ALL, [
        "a former employee was awarded compensation after a tribunal found the dismissal unfair",
        "the bank settled a wrongful termination claim brought by a dismissed staff member",
        "a labour court ordered payment to an ex-employee who had challenged the termination",
    ], [
        "termination carried out without the required notice procedure",
        "failure to follow the disciplinary process before dismissal",
        "an unfair dismissal ruled by the labour court",
    ]),
    Scenario("EPWS-2", EPWS, ALL, [
        "a settlement was paid to an employee who had filed a discrimination complaint",
        "a harassment claim by a staff member against a line manager was settled out of court",
        "the bank paid damages after a staff grievance about unequal treatment was upheld",
    ], [
        "discriminatory treatment of the employee by the line manager",
        "harassment complaints not acted on by management",
        "unequal pay practices within the team",
    ]),
    Scenario("EPWS-3", EPWS, ALL, [
        "an employee was injured after slipping on a wet floor and received compensation",
        "a staff member was hurt when shelving collapsed in the archive room and a claim was paid",
        "a workplace injury claim was paid to an employee who fell on the office staircase",
    ], [
        "unsafe conditions at the workplace",
        "missing safety signage in the staff area",
        "poor maintenance of the office premises affecting staff safety",
    ]),
    Scenario("EPWS-4", EPWS, ALL, [
        "back pay was awarded to a group of employees for overtime that had not been paid",
        "a class claim for unpaid overtime by call centre staff was settled",
        "the bank paid arrears to staff after a wage claim over unpaid working hours succeeded",
    ], [
        "overtime hours not recorded by the payroll process",
        "breach of working time rules by management",
        "incorrect classification of staff as exempt from overtime",
    ]),
    Scenario("EPWS-5", EPWS, ALL, [
        "the labour inspectorate imposed a penalty after an inspection found health and safety breaches",
        "a fine was issued by the safety authority following an inspection of staff working conditions",
        "an inspection of the premises led to a penalty for breaches of occupational safety rules",
    ], [
        "non-compliance with occupational health and safety rules",
        "expired fire safety training of staff",
        "blocked emergency exits in the staff work area",
    ], holdout=True),
    Scenario("EPWS-6", EPWS, ALL, [
        "an arbitration with the staff union ended with the bank paying compensation to affected employees",
        "employees received a payout after the union challenged changes made to their contracts",
        "a collective dispute over staff benefits was settled with a payment to union members",
    ], [
        "contract terms changed without consulting the union",
        "breach of the collective labour agreement",
        "withdrawal of staff benefits without notice",
    ], holdout=True),

    # ------- Clients, Products and Business Practices -------
    Scenario("CPBP-1", CPBP, INVEST, [
        "customers were sold an investment product that did not match their risk profile and had to be compensated",
        "redress was paid to clients after a review found the product had been mis-sold",
        "complaints about an insurance-linked product led to refunds to affected customers",
    ], [
        "mis-selling of the product by sales staff",
        "sales targets that encouraged unsuitable recommendations",
        "risk profiling not completed before the sale",
    ]),
    Scenario("CPBP-2", CPBP, ALL, [
        "the regulator fined the bank for weaknesses in its anti-money laundering controls",
        "a penalty was imposed after an inspection found customer due diligence files incomplete",
        "the supervisor issued a fine for failures in monitoring suspicious customer activity",
    ], [
        "inadequate customer due diligence on high-risk clients",
        "deficient transaction monitoring rules",
        "know-your-customer reviews not performed on time",
    ]),
    Scenario("CPBP-3", CPBP, ALL, [
        "confidential client information was disclosed to another client and compensation was paid",
        "statements containing personal data were sent to the wrong customers, leading to a penalty from the data protection authority",
        "a client sued after details of its transactions were shared with a competitor",
    ], [
        "breach of client confidentiality obligations",
        "improper disclosure of customer data",
        "client information shared without consent",
    ]),
    Scenario("CPBP-4", CPBP, INVEST + ["Corporate Finance"], [
        "a client was compensated after acting on advice that ignored its stated investment limits",
        "the bank settled a claim that an adviser had breached his fiduciary duty to a client",
        "a mandate was managed outside the agreed guidelines and the client was reimbursed",
    ], [
        "a breach of fiduciary duty towards the client",
        "advice given outside the client mandate",
        "investment guidelines of the client not respected",
    ]),
    Scenario("CPBP-5", CPBP, RETAIL + ["Commercial Banking", "Retail Brokerage"], [
        "customers were charged fees that were not in the published tariff and refunds were made",
        "a product was marketed with a rate that was not honoured and customers were reimbursed",
        "the bank refunded customers after its advertising of a savings product was found misleading",
    ], [
        "misleading product advertising",
        "fees charged contrary to the published tariff",
        "unfair terms in the product documentation",
    ], holdout=True),
    Scenario("CPBP-6", CPBP, PAY + ["Trading and Sales"], [
        "the authority imposed a penalty for processing transactions involving a sanctioned party",
        "a fine followed the discovery that payments had been made for a customer on a sanctions list",
        "the regulator penalised the bank for dealing with an entity subject to sanctions",
    ], [
        "sanctions screening that was not applied to the customer",
        "a business practice of overriding sanctions alerts",
        "an outdated sanctions list used in screening",
    ], holdout=True),

    # ---------------- Damage to Physical Assets ----------------
    Scenario("DPA-1", DPA, ALL, [
        "heavy rain flooded the ground floor of the building and destroyed furniture and equipment",
        "flood water entered the premises and damaged the vault room and office equipment",
        "the basement archive was flooded after a river overflowed and records and fittings were lost",
    ], [
        "flooding after exceptional rainfall",
        "a river overflowing its banks",
        "storm water entering the building",
    ]),
    Scenario("DPA-2", DPA, ALL, [
        "a fire broke out on the second floor and destroyed workstations and fittings",
        "fire damaged the office premises and the equipment stored there",
        "an electrical fire burned part of the building and its contents",
    ], [
        "a fire started by an electrical short circuit",
        "fire spreading from a neighbouring building",
        "an overheated air-conditioning unit catching fire",
    ]),
    Scenario("DPA-3", DPA, ALL, [
        "an earthquake caused structural damage to the building and broke equipment",
        "the premises were damaged by a strong earthquake and had to be repaired",
        "cracks appeared in the building after an earthquake and fixtures were destroyed",
    ], [
        "a strong earthquake in the region",
        "seismic activity damaging the structure",
        "an earthquake of magnitude above six",
    ]),
    Scenario("DPA-4", DPA, ALL, [
        "the building front and two ATMs were smashed during street protests",
        "rioters broke windows and set fire to furniture at the premises",
        "vandals damaged the entrance, signage and cash machines overnight",
    ], [
        "vandalism during civil unrest",
        "rioting in the city centre",
        "deliberate damage by a crowd",
    ]),
    Scenario("DPA-5", DPA, ALL, [
        "a storm tore off part of the roof and rain ruined equipment on the top floor",
        "high winds brought down the signage and damaged the roof and windows",
        "a hailstorm damaged the roof, external units and parked company vehicles",
    ], [
        "a severe storm with high winds",
        "wind damage to the roof",
        "a hailstorm in the area",
    ], holdout=True),
    Scenario("DPA-6", DPA, ALL, [
        "a truck crashed into the front of the building and destroyed the entrance and an ATM",
        "a company vehicle carrying equipment was wrecked in a road accident",
        "a car hit the outside wall of the premises and damaged the lobby",
    ], [
        "a road traffic accident",
        "a vehicle losing control and hitting the building",
        "a collision involving a third-party truck",
    ], holdout=True),

    # ------- Business Disruption and System Failures -------
    Scenario("BDSF-1", BDSF, ALL, [
        "the core banking system was unavailable for several hours and transactions could not be processed",
        "an outage of the core system stopped all postings and customers had to be compensated",
        "the main banking platform went down and penalty interest was paid to counterparties",
    ], [
        "an outage of the core banking system",
        "a database lock in the core platform",
        "failure of the main application server",
    ]),
    Scenario("BDSF-2", BDSF, PAY, [
        "the payment gateway stopped responding and card and online payments failed",
        "the switch was down for most of the day and settlement penalties were incurred",
        "payments were processed twice when the gateway restarted and compensation was paid",
    ], [
        "downtime of the payment gateway",
        "a software fault in the switch",
        "a failed restart of the gateway service",
    ]),
    Scenario("BDSF-3", BDSF, ALL, [
        "a telecom link failure cut off connectivity and business was interrupted",
        "the network connection to the data centre dropped and services were unavailable",
        "connectivity was lost after the line of the telecom provider failed and deals could not be executed",
    ], [
        "failure of the telecom link",
        "a network outage at the service provider",
        "loss of connectivity to the data centre",
    ]),
    Scenario("BDSF-4", BDSF, ALL, [
        "a new software release corrupted balances and the system had to be rolled back",
        "an overnight patch caused the application to crash at start of day and processing was delayed",
        "a system upgrade led to wrong interest calculations by the application",
    ], [
        "a defective software release",
        "an untested patch deployed to production",
        "a bug introduced by the system upgrade",
    ]),
    Scenario("BDSF-5", BDSF, ALL, [
        "a power cut hit the data centre and the backup supply did not start, stopping all services",
        "servers shut down when the uninterruptible power supply failed during a grid outage",
        "the data hall lost power and systems were offline until the generator was repaired",
    ], [
        "failure of the uninterruptible power supply",
        "a power outage at the data centre",
        "a generator that did not start",
    ], holdout=True),
    Scenario("BDSF-6", BDSF, ALL, [
        "a storage array failed and a day of transaction data had to be rebuilt",
        "a disk failure corrupted the database and services were suspended during recovery",
        "the hardware failure of a server made the trading application unusable",
    ], [
        "hardware failure of the storage array",
        "a disk failure in the database server",
        "corruption of the database after a hardware fault",
    ], holdout=True),

    # ------- Execution, Delivery and Process Management -------
    Scenario("EDPM-1", EDPM, PAY + ["Trading and Sales", "Retail Brokerage"], [
        "an operator keyed a payment with an extra zero and the excess could not be fully recalled",
        "a payment file was released twice by mistake and some beneficiaries did not return the funds",
        "an order was entered with the wrong quantity and had to be reversed at a loss",
    ], [
        "a manual keying error by the operator",
        "a data entry mistake during processing",
        "a duplicate release caused by human error",
    ]),
    Scenario("EDPM-2", EDPM, ALL, [
        "a regulatory return was filed after the deadline and a late filing penalty was charged",
        "a mandatory report was submitted with errors and the bank was penalised",
        "a tax filing deadline was missed and the bank paid a surcharge",
    ], [
        "a missed reporting deadline",
        "errors in the preparation of the report",
        "the filing calendar not being followed",
    ]),
    Scenario("EDPM-3", EDPM, PAY + ["Agency Services", "Retail Brokerage"], [
        "funds were credited to the wrong account and the recipient withdrew them before the error was noticed",
        "a securities trade settled to the wrong counterparty and compensation was paid",
        "a transfer was delivered to an incorrect beneficiary because of a processing mistake",
    ], [
        "an incorrect account number captured during processing",
        "a settlement instruction processed wrongly",
        "wrong beneficiary details entered by mistake",
    ]),
    Scenario("EDPM-4", EDPM, LENDING + ["Trading and Sales", "Agency Services"], [
        "collateral could not be enforced because the security documents had never been completed",
        "a margin call was not issued on time and the exposure was left uncovered",
        "a guarantee expired unnoticed and the claim against the guarantor failed",
    ], [
        "incomplete legal documentation",
        "collateral monitoring not performed",
        "missing security documents in the file",
    ]),
    Scenario("EDPM-5", EDPM, ALL, [
        "an outsourced processor made mistakes in statement printing and the reissue cost fell on the bank",
        "a vendor delivered the cheque books late and the bank compensated customers",
        "a dispute with a service provider over wrongly performed work ended in a settlement",
    ], [
        "an error by the outsourced vendor",
        "poor delivery by the service provider",
        "vendor performance below the agreed standard",
    ], holdout=True),
    Scenario("EDPM-6", EDPM, ALL, [
        "an old difference on a suspense account could not be explained and was written off",
        "unmatched items on the nostro account built up and part had to be written off",
        "an accounting entry posted to the wrong ledger led to a write-off when it was found",
    ], [
        "a reconciliation break that was not cleared",
        "an accounting error in the ledger posting",
        "suspense items not reviewed on time",
    ], holdout=True),
]

BY_ID = {s.sid: s for s in SCENARIOS}
