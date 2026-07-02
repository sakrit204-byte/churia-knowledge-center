# Churia Knowledge Center — API Access Onboarding & Prerequisites

**Government of Nepal · Ministry of Forests and Environment**

This document defines everything a partner website or organisation must prepare
and complete **before** the Churia Knowledge Center (CKC) administrator can issue
an API key for direct access to our published data.

> New here? Once you have a key, the day-to-day usage is covered separately in
> the **API Users Guide** (`/api/v1/data/guide`). This document is only about
> *getting approved and onboarded*.

---

## 1. Who may request access

API access is granted to identifiable, legitimate organisations, typically:

- Government ministries, departments, provincial/local bodies, and projects;
- Universities, research institutes, and academic bodies;
- Registered non-profits / NGOs working on forestry, climate, or watershed topics;
- Verified private organisations with a clear, lawful public-interest use.

Anonymous individuals and unverifiable requesters are **not** granted keys.

---

## 2. Prerequisites — prepare these BEFORE you request

### 2.1 Organisational

- [ ] **Legal name** of the organisation and its official website domain.
- [ ] **Registration / identity proof** (government registration number, PAN/VAT,
      university/agency identifier, or equivalent).
- [ ] A **designated technical contact** with an **official/institutional email**
      (not a free webmail address such as gmail/yahoo/outlook).
- [ ] A named **authorised representative** who can accept the terms of use.

### 2.2 Purpose & scope

- [ ] A short written **use-case statement**: what data you need, why, and how it
      will be presented or processed on your side.
- [ ] **Expected request volume** (roughly how many calls/day) and whether you
      will cache responses.
- [ ] Confirmation of whether the data will be **republished** and, if so, where.

### 2.3 Technical readiness

- [ ] A **server-side** integration that keeps the key secret (a key must **never**
      be embedded in browser/mobile client code, public repos, or shared docs).
- [ ] Ability to send the key in the **`X-API-Key`** HTTP header and to parse JSON.
- [ ] A way to **store the key securely** (secrets manager or server environment
      variable), because it is shown **only once** at issuance.
- [ ] Agreement to **cache** results and respect the global rate limit (no
      aggressive polling / scraping loops).

### 2.4 Legal & data handling

- [ ] Acceptance of the **Terms of Use** (Section 7).
- [ ] Commitment to **attribute** the Ministry of Forests and Environment / Churia
      Knowledge Center wherever the data is shown.
- [ ] Commitment **not to re-sell** the data or misrepresent it, and to respect any
      licensing on the underlying source documents.
- [ ] A named contact for **security/abuse** notifications.

---

## 3. The access-request procedure (step by step)

1. **Submit a request.** Send the completed request template (Section 6) to the
   CKC administrator (**shramish4@gmail.com** or your assigned contact) from your
   organisation's official email.
2. **Verification.** CKC verifies your organisation's identity, the institutional
   email, and the stated use case.
3. **Terms acceptance.** Your authorised representative confirms acceptance of the
   Terms of Use in writing (email reply is sufficient).
4. **Approval.** The CKC superadmin approves the request.
5. **Key issuance.** The superadmin issues a **named key** for your organisation
   from *Admin → API Extraction → Data API & Keys → Issue key*. The full key is
   shown **once** and shared with your technical contact over a secure channel.
6. **Integration & test.** You store the key, call `GET /api/v1/data/documents`
   with the `X-API-Key` header, and confirm access. (See the API Users Guide.)
7. **Go live.** Begin using the data within the agreed scope.

Typical turnaround after a complete request: a few working days.

---

## 4. Administrator checklist (what CKC verifies before issuing)

The superadmin will **not** issue a key until all of the following are satisfied:

- [ ] Organisation identity verified (registration + official domain).
- [ ] Request came from an **institutional email** on that domain.
- [ ] Use case is lawful, in scope, and clearly stated.
- [ ] Expected volume is reasonable (caching confirmed).
- [ ] Terms of Use accepted by an authorised representative.
- [ ] Technical contact recorded for support/abuse.
- [ ] A **separate, named key** is created per partner (never shared between
      organisations) so access can be audited and revoked individually.

---

## 5. After you receive your key

- **Store it securely** and never expose it client-side. If it leaks, notify CKC
  immediately — it will be revoked and reissued.
- **Rotation:** request a new key periodically for good hygiene; the old one is
  revoked once you confirm the new one works.
- **Revocation:** CKC may revoke a key at any time for misuse, inactivity, or on
  your request. Revocation takes effect immediately.
- **Monitoring:** every call updates the key's "last used" timestamp on our side;
  usage may be audited.
- **Support:** contact the CKC administrator for scope changes or problems.

---

## 6. Request template (copy, fill in, and email)

```
To: CKC Administrator
Subject: API access request — <Organisation name>

1. Organisation legal name:
2. Official website / domain:
3. Registration / identity number:
4. Authorised representative (name, title):
5. Technical contact (name, institutional email):
6. Use case (what data, why, how it will be used):
7. Expected request volume per day:
8. Will data be republished? (yes/no; where):
9. We accept the CKC API Terms of Use: (yes/no)
10. Security/abuse contact:
```

---

## 7. Terms of Use (summary)

By using a CKC API key you agree that you will:

1. Access **published** data only, within the approved scope.
2. Keep the key **confidential and server-side**; one key per organisation.
3. **Attribute** the Ministry of Forests and Environment / Churia Knowledge Center.
4. **Not re-sell**, misrepresent, or misuse the data, and respect source licensing.
5. **Cache** responses and respect rate limits; no scraping/abusive loops.
6. Accept that access may be **revoked at any time** for violations.

Non-compliance results in immediate revocation and possible reporting to the
relevant authority.
