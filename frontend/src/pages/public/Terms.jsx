import { Link } from "react-router-dom";

import LegalPage from "./LegalPage";

// HopMail Terms of Service. Descriptions of the Service match what the product
// actually does; nothing here promises features it does not have.

const SUMMARY = [
  ["Access by approval", "Every company is reviewed and approved before it can use HopMail."],
  ["Your data, your ownership", "You own your mail. We use it only to provide the Service to you."],
  ["Automation with review", "HopMail routes mail automatically, but it can be wrong. Uncertain mail waits for a person."],
  ["Leave whenever you like", "Disconnect your inbox or close your account at any time."],
];

const SECTIONS = [
  {
    id: "acceptance",
    nav: "Acceptance",
    kicker: "AGREEMENT",
    title: "Acceptance of these terms",
    body: (
      <>
        <p>
          These Terms of Service (the “<strong>Terms</strong>”) form a binding agreement between HopMail
          (“<strong>HopMail</strong>”, “<strong>we</strong>”, “<strong>us</strong>”) and the organisation that
          requests access to the Service (the “<strong>Customer</strong>”, “<strong>you</strong>”), together with
          each person who uses the Service on the Customer’s behalf.
        </p>
        <p>
          By requesting access, creating an account, accepting an invitation or using the Service, you agree to
          these Terms and to our <Link to="/privacy">Privacy Policy</Link>. If you accept these Terms on behalf of
          an organisation, you confirm that you have authority to bind it. If you do not agree, do not use the
          Service.
        </p>
      </>
    ),
  },
  {
    id: "service",
    nav: "The Service",
    kicker: "THE SERVICE",
    title: "What HopMail provides",
    body: (
      <>
        <p>HopMail connects to a Customer’s shared Gmail inbox and, for each new message:</p>
        <ul>
          <li>applies the Customer’s routing phrases and, where no phrase decides, automated classification to determine the responsible department;</li>
          <li>forwards the message to that department’s address from the connected account;</li>
          <li>assesses sentiment and importance, and alerts the relevant people when a message is urgent or negative; and</li>
          <li>holds messages it cannot route with confidence in a review queue for a person to decide.</li>
        </ul>
        <p>
          We may improve, modify or discontinue features from time to time. Where a change materially reduces the
          functionality of the Service, we will give reasonable notice.
        </p>
      </>
    ),
  },
  {
    id: "accounts",
    nav: "Accounts",
    kicker: "ACCOUNTS",
    title: "Eligibility, accounts and roles",
    body: (
      <>
        <p>
          The Service is offered to businesses and other organisations. Access is granted only after a request has
          been reviewed and approved by HopMail; we may decline a request at our discretion.
        </p>
        <ul>
          <li><strong>Client heads</strong> set up the company, connect the inbox, configure departments and invite department heads.</li>
          <li><strong>Department heads</strong> see and act on the mail routed to their own department only.</li>
        </ul>
        <p>
          You are responsible for keeping sign-in credentials confidential, for all activity under your accounts,
          and for ensuring that the people you invite comply with these Terms. Notify us promptly of any
          unauthorised use.
        </p>
      </>
    ),
  },
  {
    id: "mailbox",
    nav: "Your inbox",
    kicker: "MAILBOX",
    title: "Connecting your inbox",
    body: (
      <>
        <p>
          To use the Service, you authorise HopMail to access a Gmail account through Google’s OAuth process. You
          represent that you own or are authorised to administer that account and the department addresses to
          which mail will be forwarded.
        </p>
        <p>
          You may revoke this access at any time from your Google Account. When access is revoked, HopMail stops
          reading and forwarding mail for that inbox. Your use of Gmail remains subject to Google’s own terms.
        </p>
      </>
    ),
  },
  {
    id: "data",
    nav: "Your data",
    kicker: "CUSTOMER DATA",
    title: "Your data and our use of it",
    body: (
      <>
        <p>
          As between you and HopMail, you retain all rights in the mail, attachments, configuration and other
          content processed through the Service (“<strong>Customer Data</strong>”).
        </p>
        <p>
          You grant HopMail a limited, non-exclusive licence to process Customer Data solely to provide, secure and
          support the Service for you, including using your team’s corrections to improve decisions for your own
          account. We will not sell Customer Data, use it for advertising, or use it to provide the Service to any
          other Customer. Our handling of personal information is described in the{" "}
          <Link to="/privacy">Privacy Policy</Link>.
        </p>
        <p>
          You are responsible for having a lawful basis to process the mail that arrives in your inbox through the
          Service, and for informing your staff and correspondents as required by law.
        </p>
      </>
    ),
  },
  {
    id: "automation",
    nav: "Automation",
    kicker: "AUTOMATION",
    title: "Automated decisions and your responsibilities",
    body: (
      <>
        <p>
          Routing, sentiment and importance are determined automatically and may occasionally be incorrect. HopMail
          reduces this risk by applying your rules first, requiring a configured confidence level before forwarding
          and sending uncertain messages for human review, but it does not guarantee that every message will be
          classified or delivered correctly or on time.
        </p>
        <div className="lg-callout">
          <span>
            HopMail is a routing tool, not a substitute for your own processes. It does not filter spam or
            malicious content, and it is not designed for time-critical or emergency communications. You remain
            responsible for monitoring your inbox and for any action taken on the messages you receive.
          </span>
        </div>
      </>
    ),
  },
  {
    id: "use",
    nav: "Acceptable use",
    kicker: "ACCEPTABLE USE",
    title: "Acceptable use",
    body: (
      <>
        <p>You agree not to, and not to allow others to:</p>
        <ol className="lg-alpha">
          <li>connect an inbox you are not authorised to access, or forward mail to addresses you do not control;</li>
          <li>use the Service to send unsolicited bulk messages or to process mail in breach of applicable law;</li>
          <li>attempt to gain unauthorised access to the Service, other accounts or our infrastructure;</li>
          <li>interfere with or disrupt the Service, or circumvent its rate limits or security measures;</li>
          <li>reverse engineer the Service, except to the extent permitted by law; or</li>
          <li>resell or provide the Service to third parties without our written consent.</li>
        </ol>
      </>
    ),
  },
  {
    id: "fees",
    nav: "Fees",
    kicker: "FEES",
    title: "Fees",
    body: (
      <p>
        Access to the Service is currently granted on request. Any fees for the Service will be agreed with you in
        writing before they apply, and you will not be charged without your prior agreement.
      </p>
    ),
  },
  {
    id: "ip",
    nav: "Ownership",
    kicker: "OWNERSHIP",
    title: "Intellectual property and feedback",
    body: (
      <>
        <p>
          HopMail and its licensors own all rights in the Service, including its software, design, name and logo.
          Except for the limited right to use the Service under these Terms, no rights are granted to you.
        </p>
        <p>
          If you send us suggestions or feedback, we may use them to improve the Service without obligation to you.
        </p>
      </>
    ),
  },
  {
    id: "termination",
    nav: "Termination",
    kicker: "TERM",
    title: "Suspension and termination",
    body: (
      <>
        <p>
          You may stop using the Service and close your account at any time. We may suspend or terminate access,
          with notice where reasonably practicable, if you materially breach these Terms, if your use poses a
          security risk, or if we are required to do so by law.
        </p>
        <p>
          On termination, HopMail stops processing mail for your inbox. Customer Data is then deleted in accordance
          with the <Link to="/privacy">Privacy Policy</Link>. Sections that by their nature should survive
          termination, including ownership, disclaimers, limitation of liability and governing law, will survive.
        </p>
      </>
    ),
  },
  {
    id: "disclaimer",
    nav: "Disclaimer",
    kicker: "DISCLAIMER",
    title: "Disclaimer of warranties",
    body: (
      <p className="lg-caps">
        Except as expressly stated in these Terms, the Service is provided “as is” and “as available”. To the
        fullest extent permitted by law, HopMail disclaims all warranties, express or implied, including warranties
        of merchantability, fitness for a particular purpose and non-infringement, and does not warrant that the
        Service will be uninterrupted, error-free or that every message will be correctly classified or delivered.
      </p>
    ),
  },
  {
    id: "liability",
    nav: "Liability",
    kicker: "LIABILITY",
    title: "Limitation of liability",
    body: (
      <>
        <p className="lg-caps">
          To the fullest extent permitted by law, HopMail will not be liable for any indirect, incidental, special,
          consequential or punitive damages, or for any loss of profits, revenue, data or goodwill, arising out of or
          relating to the Service. HopMail’s total liability for all claims relating to the Service will not exceed
          the amounts paid by you to HopMail for the Service in the twelve months before the claim arose.
        </p>
        <p>Nothing in these Terms limits liability that cannot be limited under applicable law.</p>
      </>
    ),
  },
  {
    id: "indemnity",
    nav: "Indemnity",
    kicker: "INDEMNITY",
    title: "Indemnity",
    body: (
      <p>
        You will defend and indemnify HopMail against third-party claims arising from Customer Data, from your
        breach of these Terms, or from your use of the Service in violation of law, and will pay any resulting
        damages and reasonable costs finally awarded or agreed in settlement.
      </p>
    ),
  },
  {
    id: "law",
    nav: "Governing law",
    kicker: "GOVERNING LAW",
    title: "Governing law and disputes",
    body: (
      <p>
        These Terms are governed by the laws of India, without regard to conflict-of-law principles. The parties
        will first attempt in good faith to resolve any dispute informally. Failing that, disputes will be subject
        to the exclusive jurisdiction of the competent courts in India.
      </p>
    ),
  },
  {
    id: "general",
    nav: "General",
    kicker: "GENERAL",
    title: "Changes and general terms",
    body: (
      <>
        <p>
          We may update these Terms from time to time. If a change is material, we will notify Customers by e-mail
          or within the Service before it takes effect. Continued use of the Service after that date constitutes
          acceptance of the updated Terms.
        </p>
        <p>
          These Terms, together with the Privacy Policy, are the entire agreement between you and HopMail regarding
          the Service. If any provision is found unenforceable, the remainder will remain in effect. Our failure to
          enforce a provision is not a waiver. You may not assign these Terms without our consent.
        </p>
      </>
    ),
  },
  {
    id: "contact",
    nav: "Contact",
    kicker: "CONTACT",
    title: "Contact us",
    body: (
      <p>
        Questions about these Terms can be sent to us through the <Link to="/?contact">contact form</Link> on our
        website.
      </p>
    ),
  },
];

export default function Terms() {
  return (
    <LegalPage
      label="LEGAL · TERMS"
      title="Terms of Service"
      lede="These terms govern your company’s use of HopMail. We have written them to be clear about what the Service does, what it does not do, and what each of us is responsible for."
      summary={SUMMARY}
      sections={SECTIONS}
      closing={{
        title: "Questions about these terms?",
        text: "Talk to us before you connect your inbox. We’ll walk you through anything that isn’t clear.",
        otherTo: "/privacy",
        otherLabel: "Read the Privacy Policy",
      }}
    />
  );
}
