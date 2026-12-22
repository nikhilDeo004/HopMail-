import { Link } from "react-router-dom";

import LegalPage from "./LegalPage";

// HopMail Privacy Policy. Every statement about data handling reflects how the
// product actually works (see backend/app: worker/mail_reader.py for Gmail
// scopes, worker/cleanup.py for retention, core/security for encryption).

function Row({ k, children }) {
  return (
    <div>
      <div>{k}</div>
      <div>{children}</div>
    </div>
  );
}

const SUMMARY = [
  ["Your mail stays yours", "We process your company's mail only to classify, forward and alert on it for you. We never sell it or use it for advertising."],
  ["Analysed in-house", "Classification runs on HopMail's own infrastructure. Mail content is not sent to third-party AI providers."],
  ["Minimum access", "We request only the Gmail permissions needed to read the connected inbox and send forwards. Tokens are encrypted at rest."],
  ["You stay in control", "Disconnect Gmail at any time, correct any decision, and ask us to export or delete your data."],
];

const SECTIONS = [
  {
    id: "scope",
    nav: "Scope",
    kicker: "SCOPE",
    title: "Who we are and what this policy covers",
    body: (
      <>
        <p>
          HopMail (“<strong>HopMail</strong>”, “<strong>we</strong>”, “<strong>us</strong>”) provides a service that
          watches a company’s shared Gmail inbox, determines which department each message belongs to, forwards it
          to that department, and alerts the right people when a message is urgent or negative (the
          “<strong>Service</strong>”).
        </p>
        <p>
          This Privacy Policy explains what information we collect through our website and the Service, how we use
          it, with whom we share it, and the choices available to you. It applies to visitors to our website, to
          people who request access, and to users of the Service, including client heads, department heads and
          administrators.
        </p>
        <div className="lg-callout">
          <span>
            <strong>Our role.</strong> For the content of mail that arrives in a connected inbox, the company that
            connects the inbox (our “<strong>Customer</strong>”) decides what is processed and why. HopMail processes
            that mail on the Customer’s behalf and on its instructions. For account and website information, HopMail
            is responsible for the processing described here.
          </span>
        </div>
      </>
    ),
  },
  {
    id: "collect",
    nav: "Data we collect",
    kicker: "INFORMATION",
    title: "Information we collect",
    body: (
      <>
        <p>We collect only the information required to operate and secure the Service:</p>
        <div className="lg-table">
          <div className="hd"><div>CATEGORY</div><div>WHAT IT INCLUDES</div></div>
          <Row k="Account information">
            Name, work e-mail address, company name and role. Passwords are never stored in readable form; we keep
            only a salted bcrypt hash. One-time verification codes are stored briefly and expire automatically.
          </Row>
          <Row k="Company configuration">
            The general inbox address, department names and addresses, routing phrases, classification profile,
            importance levels, alert preferences and invited department heads.
          </Row>
          <Row k="Mailbox access">
            The Google OAuth token that lets the Service read the connected inbox and send forwards. Tokens are
            encrypted before they are stored.
          </Row>
          <Row k="Mail content">
            For each message received in the connected inbox: sender, recipients, subject, body, attachments,
            timestamps and Gmail message identifiers.
          </Row>
          <Row k="Analysis and feedback">
            The department, sentiment, importance and confidence assigned to each message, whether it needs review,
            and any corrections made by your team.
          </Row>
          <Row k="Operational records">
            Notifications, delivery status of alert e-mails, audit logs of administrative actions, error logs, and
            records of model usage needed to run and troubleshoot the Service.
          </Row>
          <Row k="Enquiries">
            Information you submit through our contact or newsletter forms, such as your name, e-mail address and
            message.
          </Row>
        </div>
        <p>
          We do not knowingly collect special categories of personal data. Such data may nevertheless appear in mail
          that senders choose to write to your inbox; it is handled in the same way as all other mail content.
        </p>
      </>
    ),
  },
  {
    id: "use",
    nav: "How we use it",
    kicker: "PURPOSE",
    title: "How we use information",
    body: (
      <>
        <p>We use the information described above for the following purposes only:</p>
        <ul>
          <li><strong>To provide the Service</strong>: reading new mail in the connected inbox, determining the responsible department, forwarding the message and sending alerts.</li>
          <li><strong>To improve accuracy for your company</strong>: corrections made by your team are stored as examples and used to improve future decisions for your own account.</li>
          <li><strong>To operate accounts</strong>: verifying e-mail addresses, reviewing access requests, signing users in and enforcing role-based permissions.</li>
          <li><strong>To secure the Service</strong>: rate-limiting sign-in attempts, locking accounts after repeated failures, keeping audit and error logs, and investigating misuse.</li>
          <li><strong>To communicate with you</strong>: responding to enquiries and sending service messages such as verification codes, invitations and alerts you have enabled.</li>
          <li><strong>To meet legal obligations</strong>: complying with applicable law and responding to lawful requests.</li>
        </ul>
        <p>
          We do not sell personal information, we do not use mail content for advertising, and we do not use one
          Customer’s mail to make decisions for another Customer.
        </p>
      </>
    ),
  },
  {
    id: "ai",
    nav: "Analysis",
    kicker: "AUTOMATED PROCESSING",
    title: "How messages are analysed",
    body: (
      <>
        <p>
          Each message is assessed in the following order. First, the Customer’s own routing phrases are applied.
          If none decides the message, a rule-based classifier and a language model operated by HopMail each
          propose a department; the message is forwarded automatically only when the result meets the configured
          confidence threshold. Where the models disagree, or confidence is low, the message is held for a person
          to review.
        </p>
        <p>
          Analysis runs on infrastructure operated by HopMail. <strong>Mail content is not sent to third-party AI
          providers and is not used to train general-purpose models.</strong>
        </p>
        <p>
          Automated decisions concern the routing of business correspondence. They do not produce legal or
          similarly significant effects on the people who write to your inbox, and every decision can be reviewed
          and corrected by your team.
        </p>
      </>
    ),
  },
  {
    id: "google",
    nav: "Google data",
    kicker: "GOOGLE DATA",
    title: "Use of Google user data",
    body: (
      <>
        <p>When a Customer connects a Gmail account, HopMail requests the following permissions:</p>
        <div className="lg-table">
          <div className="hd"><div>PERMISSION</div><div>WHY WE NEED IT</div></div>
          <Row k="gmail.modify">To read new messages arriving in the connected inbox and keep track of which messages have been processed.</Row>
          <Row k="gmail.send">To forward each message to the responsible department from the connected account.</Row>
        </div>
        <p>
          HopMail’s use and transfer of information received from Google APIs adheres to the{" "}
          <a href="https://developers.google.com/terms/api-services-user-data-policy" target="_blank" rel="noreferrer">
            Google API Services User Data Policy
          </a>
          , including the Limited Use requirements. Google user data is used only to provide the features
          described in this policy, is not transferred to others except as necessary to provide the Service or as
          required by law, and is never used for advertising.
        </p>
        <p>
          You can revoke HopMail’s access at any time from your Google Account’s security settings. Once access is
          revoked, the Service stops reading and forwarding mail for that inbox.
        </p>
      </>
    ),
  },
  {
    id: "share",
    nav: "Sharing",
    kicker: "DISCLOSURE",
    title: "How information is shared",
    body: (
      <>
        <p>We share information only in the following circumstances:</p>
        <ul>
          <li><strong>Within your company.</strong> Client heads can see all mail for their company. Department heads can see only the mail routed to their own department.</li>
          <li><strong>With Google.</strong> Mail is read from and forwarded through the connected Gmail account using Google’s APIs, and alert e-mails are delivered through an e-mail service.</li>
          <li><strong>With service providers</strong> that host and operate our infrastructure, under obligations of confidentiality and only as needed to provide the Service.</li>
          <li><strong>For legal reasons</strong>, where disclosure is required by law, regulation or valid legal process, or is necessary to protect the rights, property or safety of HopMail, our Customers or others.</li>
          <li><strong>In a business transfer</strong>, such as a merger or acquisition, in which case this policy will continue to apply to the information transferred.</li>
        </ul>
      </>
    ),
  },
  {
    id: "retention",
    nav: "Retention",
    kicker: "RETENTION",
    title: "How long we keep information",
    body: (
      <>
        <p>
          We keep account information, company configuration, mail records and feedback for as long as the
          Customer’s account remains active, so that the Service can operate and your team can review past
          decisions. Certain records are removed automatically:
        </p>
        <ul>
          <li>One-time verification codes and unaccepted invitations are removed once they expire.</li>
          <li>Expired or revoked sign-in sessions and password-reset links are deleted 30 days after they expire or are used.</li>
        </ul>
        <p>
          When an account is closed, or on a verified request from the Customer, we delete or anonymise the
          associated information, except where we must keep it to comply with legal obligations, resolve disputes
          or enforce our agreements.
        </p>
      </>
    ),
  },
  {
    id: "security",
    nav: "Security",
    kicker: "SECURITY",
    title: "How we protect information",
    body: (
      <>
        <p>We apply technical and organisational measures appropriate to the nature of the data, including:</p>
        <ul>
          <li>Encryption of Gmail access tokens before storage.</li>
          <li>Salted bcrypt hashing of passwords.</li>
          <li>Short-lived access tokens with rotating refresh tokens, and rate limits and temporary lockouts on sign-in.</li>
          <li>Role-based access, so each user sees only the mail their role permits.</li>
          <li>Manual approval of every company before it can use the Service, and audit logs of administrative actions.</li>
        </ul>
        <p>
          No method of transmission or storage is completely secure. If we become aware of a security incident
          affecting your information, we will notify affected Customers without undue delay and as required by law.
        </p>
      </>
    ),
  },
  {
    id: "storage",
    nav: "Cookies",
    kicker: "YOUR BROWSER",
    title: "Browser storage and cookies",
    body: (
      <>
        <p>
          The HopMail web application stores your sign-in session and your theme preference in your browser’s local
          storage so that you remain signed in and see the interface the way you chose. These items are strictly
          necessary for the Service to function.
        </p>
        <p>We do not use advertising cookies, cross-site tracking or third-party analytics on our website or application.</p>
      </>
    ),
  },
  {
    id: "rights",
    nav: "Your rights",
    kicker: "YOUR RIGHTS",
    title: "Your choices and rights",
    body: (
      <>
        <p>Depending on where you live, you may have the right to:</p>
        <ol className="lg-alpha">
          <li>access the personal information we hold about you;</li>
          <li>correct information that is inaccurate or incomplete;</li>
          <li>request deletion of your information;</li>
          <li>receive a copy of your information in a portable format;</li>
          <li>object to or restrict certain processing; and</li>
          <li>withdraw consent where processing is based on consent.</li>
        </ol>
        <p>
          If you are a sender or recipient of mail processed on behalf of a Customer, please direct your request to
          that company in the first instance; we will assist the Customer in responding. Otherwise, you may contact
          us directly. We will respond within the time required by applicable law and may need to verify your
          identity first.
        </p>
      </>
    ),
  },
  {
    id: "children",
    nav: "Children",
    kicker: "CHILDREN",
    title: "Children’s privacy",
    body: (
      <p>
        The Service is designed for businesses and is not directed to anyone under the age of 18. We do not
        knowingly collect personal information from children. If you believe a child has provided us with
        information, please contact us and we will delete it.
      </p>
    ),
  },
  {
    id: "changes",
    nav: "Changes",
    kicker: "UPDATES",
    title: "Changes to this policy",
    body: (
      <p>
        We may update this Privacy Policy as the Service evolves or as the law requires. The “Last updated” date at
        the top of this page shows when it was last revised. If a change materially affects how we handle your
        information, we will notify Customers by e-mail or within the Service before it takes effect.
      </p>
    ),
  },
  {
    id: "contact",
    nav: "Contact",
    kicker: "CONTACT",
    title: "Contact us",
    body: (
      <p>
        For questions about this policy or to exercise your rights, please write to us through the{" "}
        <Link to="/?contact">contact form</Link> on our website. Please read this policy together with our{" "}
        <Link to="/terms">Terms of Service</Link>.
      </p>
    ),
  },
];

export default function Privacy() {
  return (
    <LegalPage
      label="LEGAL · PRIVACY"
      title="Privacy Policy"
      lede="Your company trusts HopMail with its inbox. This policy sets out, plainly and precisely, what we collect, why we collect it, and how we protect it."
      summary={SUMMARY}
      sections={SECTIONS}
      closing={{
        title: "Questions about your data?",
        text: "We’re happy to explain any part of this policy or help you exercise your rights.",
        otherTo: "/terms",
        otherLabel: "Read the Terms of Service",
      }}
    />
  );
}
