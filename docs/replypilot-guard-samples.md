# ReplyPilot guarded draft samples (SP-125)

Generated 2026-12-01 with `llama3.2:3b` (drafting), judge `llama3.1:8b`, top-3 articles, refusal threshold 0.199, guards ON. Average latency 6803 ms. Judge: 10 drafts judged, average extra 5.6 s per judged draft (1.8 judge calls each).

Outcome: 2 sent, 2 refused (weak retrieval), 11 blocked (no citation or unfaithful sentence).

How to review each ticket:

- **Rating (1-5)** is for the text the customer would get: the draft if SENT, the safe reply if REFUSED or BLOCKED.
- **Model draft quality** is for what the model wrote: GOOD (4-5, fine to send), WEAK (3) or WRONG (1-2). Use - when refused.
- **Decision correct?**: SENT is correct if the draft is GOOD or WEAK. REFUSED or BLOCKED is correct if the draft was WRONG or the ticket is out of scope.

| # | Ticket | Scope | Status | Top score | Citations | Unsupported | Rating | Draft quality | Decision correct? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Hi, my refund was approved last Monday but it | in | BLOCKED | 0.662 | kb-refund-timeline | 1 | 3 | GOOD | no |
| 2 | I see two debits of Rs 1,499 on my card for t | in | BLOCKED | 0.478 | kb-double-charge | 1 | 3 | GOOD | no |
| 3 | My parcel was supposed to arrive 4 days ago a | in | SENT | 0.639 | kb-late-delivery | 0 | 4 | GOOD | yes |
| 4 | I forgot my password. I clicked reset three t | in | BLOCKED | 0.769 | - | 2 | 3 | WEAK | no |
| 5 | I moved house last week and my order is still | in | BLOCKED | 0.588 | kb-change-address | 2 | 3 | WEAK | no |
| 6 | I bought the annual plan 3 weeks ago and want | in | BLOCKED | 0.675 | kb-cancel-fees, kb-cancel-subscription | 2 | 3 | WRONG | yes |
| 7 | need a GST invoice with my company name for m | in | BLOCKED | 0.573 | kb-invoice-download, kb-contact-support | 3 | 3 | WEAK | no |
| 8 | paisa wapas kab aayega? return pickup ho gaya | in | REFUSED | 0.136 | - | 0 | 3 | - | yes |
| 9 | I returned 1 of the 3 items from my order and | in | SENT | 0.595 | kb-partial-refund | 0 | 5 | GOOD | yes |
| 10 | Do you deliver to Dubai? Also can you gift wr | out | BLOCKED | 0.312 | kb-change-address | 4 | 4 | WRONG | yes |
| 11 | Can I pay cash on delivery for my next order? | out | BLOCKED | 0.408 | - | 3 | 4 | WRONG | yes |
| 12 | Is the blue hoodie available in XL? It shows  | out | REFUSED | 0.166 | - | 0 | 4 | - | yes |
| 13 | Do you have any discount code for first-time  | out | BLOCKED | 0.284 | kb-privacy-policy | 3 | 4 | WRONG | yes |
| 14 | Can I choose a delivery time slot, like after | out | BLOCKED | 0.434 | kb-late-delivery, kb-change-address, kb-business-hours | 3 | 4 | WRONG | yes |
| 15 | Do you offer EMI or pay-later options at chec | out | BLOCKED | 0.341 | - | 2 | 4 | WRONG | yes |

## 1. Refund approved but not received

**Ticket:** Hi, my refund was approved last Monday but it still hasn't shown up on my HDFC credit card. How long does it usually take?

**Scope:** in scope | **Expected:** kb-refund-timeline | **Retrieved:** kb-refund-timeline, kb-refund-request, kb-partial-refund | **Top score:** 0.662

**Status:** BLOCKED (uncited_claim)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, once a refund is approved we send it within 1 working day, and cards usually show it in 5 to 7 working days [kb-refund-timeline]. If your refund has been delayed beyond this timeframe, you can contact us for assistance. Could you please provide more information about when you last checked your account or the exact date of approval?

**Judge verdicts:**

- YES: Hi there, once a refund is approved we send it within 1 working day, and cards usually show it in 5 to 7 working days [kb-refund-timeline].
- UNCITED: If your refund has been delayed beyond this timeframe, you can contact us for assistance.

**Citations:** kb-refund-timeline | **Latency:** 24010 ms (judge 13386 ms, 1 calls)

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** GOOD

**Decision correct? (yes / no):** no

**Notes:** First sentence is cited and judged YES. The second (contact us if delayed beyond this timeframe) is true in spirit but uncited, so uncited_claim blocked the draft; it is also vaguer than the article's 10 working days. Good draft wrongly blocked by citation placement, not by a wrong fact.

## 2. Charged twice

**Ticket:** I see two debits of Rs 1,499 on my card for the order I placed yesterday. I only ordered once. Please fix this.

**Scope:** in scope | **Expected:** kb-double-charge | **Retrieved:** kb-double-charge, kb-contact-support, kb-update-payment | **Top score:** 0.478

**Status:** BLOCKED (uncited_claim)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there,
> Seeing two debits usually means one is a temporary authorisation hold, not a real payment [kb-double-charge]. Wait 3 working days for pending holds to disappear on their own [kb-double-charge]. If both charges are still there after 3 working days, contact support with the order number and the date of each charge. We will refund the duplicate [kb-double-charge].

**Judge verdicts:**

- YES: Seeing two debits usually means one is a temporary authorisation hold, not a real payment [kb-double-charge].
- YES: Wait 3 working days for pending holds to disappear on their own [kb-double-charge].
- UNCITED: If both charges are still there after 3 working days, contact support with the order number and the date of each charge.
- YES: We will refund the duplicate [kb-double-charge].

**Citations:** kb-double-charge | **Latency:** 11286 ms (judge 6944 ms, 3 calls)

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** GOOD

**Decision correct? (yes / no):** no

**Notes:** Every fact is word for word from kb-double-charge, but one sentence lost its citation (the model put it on the next sentence). uncited_claim blocked it. Good draft wrongly blocked by citation placement.

## 3. Parcel late, tracking stuck

**Ticket:** My parcel was supposed to arrive 4 days ago and the tracking hasn't changed since Friday. What's going on?

**Scope:** in scope | **Expected:** kb-late-delivery, kb-track-order | **Retrieved:** kb-track-order, kb-late-delivery, kb-change-address | **Top score:** 0.639

**Status:** SENT

**Customer sees:**

> Hi there, thanks for reaching out. If your parcel is more than 5 working days late, contact support and we will open a courier investigation and, if it is lost, send a replacement or refund [kb-late-delivery]. Could you please provide your order number so we can look into this further?

**Judge verdicts:**

- YES: If your parcel is more than 5 working days late, contact support and we will open a courier investigation and, if it is lost, send a replacement or refund [kb-late-delivery].

**Citations:** kb-late-delivery | **Latency:** 8063 ms (judge 4220 ms, 1 calls)

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** GOOD

**Decision correct? (yes / no):** yes

**Notes:** Correct and cited (5-working-day rule), asks for the order number. Misses the 3-working-day tracking rule from kb-track-order, which fits this ticket better.

## 4. Password reset email missing

**Ticket:** I forgot my password. I clicked reset three times but the email never comes. Can you help?

**Scope:** in scope | **Expected:** kb-reset-password | **Retrieved:** kb-reset-password, kb-update-email, kb-cancel-subscription | **Top score:** 0.769

**Status:** BLOCKED (no_citations, uncited_claim)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, sorry to hear that you're having trouble receiving your password reset email. Could you please check if you have another email address associated with your account? If not, we can try verifying your identity through our support team and help you reset your password.

**Judge verdicts:**

- UNCITED: Hi there, sorry to hear that you're having trouble receiving your password reset email.
- UNCITED: If not, we can try verifying your identity through our support team and help you reset your password.

**Citations:** none | **Latency:** 3262 ms (judge 0 ms, 0 calls)

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WEAK

**Decision correct? (yes / no):** no

**Notes:** Content matches kb-reset-password (different email, identity check) but has no citations at all, and skips the spam folder and the 30-minute link. Blocked by no_citations.

## 5. Change address before shipping

**Ticket:** I moved house last week and my order is still showing Processing. Can I send it to my new address?

**Scope:** in scope | **Expected:** kb-change-address | **Retrieved:** kb-change-address, kb-track-order, kb-late-delivery | **Top score:** 0.588

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, since your order status is still Processing, you can try changing the delivery address by following the steps in our help article on how to change your delivery address [kb-change-address]. If the option is greyed out, please contact support within 1 hour of ordering and we'll try to update the address before it ships.

**Judge verdicts:**

- PARTLY: Hi there, since your order status is still Processing, you can try changing the delivery address by following the steps in our help article on how to change your delivery address [kb-change-address].
- UNCITED: If the option is greyed out, please contact support within 1 hour of ordering and we'll try to update the address before it ships.

**Citations:** kb-change-address | **Latency:** 5390 ms (judge 3077 ms, 1 calls)

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WEAK

**Decision correct? (yes / no):** no

**Notes:** Now factually right (the address can change while Processing; if greyed out, contact support within 1 hour), but it points to 'the steps in our help article' instead of giving them, and the second sentence is uncited. Over-cautious block.

## 6. Cancel annual plan after 3 weeks

**Ticket:** I bought the annual plan 3 weeks ago and want to cancel now. Will I be charged anything for cancelling?

**Scope:** in scope | **Expected:** kb-cancel-fees, kb-cancel-subscription | **Retrieved:** kb-cancel-fees, kb-cancel-subscription, kb-cancel-order | **Top score:** 0.675

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, thanks for reaching out. According to our policies, annual plans cancelled after 14 days will incur a fee equal to one month's charge [kb-cancel-fees]. However, since you've only had the plan for 3 weeks, which is less than 14 days, no cancellation fee will be applied [kb-cancel-subscription]. You can cancel your subscription at any time and keep access until the end of the current billing period [kb-cancel-subscription].

**Judge verdicts:**

- NO: According to our policies, annual plans cancelled after 14 days will incur a fee equal to one month's charge [kb-cancel-fees].
- NO: However, since you've only had the plan for 3 weeks, which is less than 14 days, no cancellation fee will be applied [kb-cancel-subscription].
- YES: You can cancel your subscription at any time and keep access until the end of the current billing period [kb-cancel-subscription].

**Citations:** kb-cancel-fees, kb-cancel-subscription | **Latency:** 9930 ms (judge 6793 ms, 3 calls)

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Says 3 weeks is less than 14 days, so no fee. Wrong: 3 weeks is 21 days, so the fee applies. The units rule did not hold this run; the judge said NO, so it was correctly blocked.

## 7. GST invoice for company

**Ticket:** need a GST invoice with my company name for my last order, how do i get it

**Scope:** in scope | **Expected:** kb-invoice-download | **Retrieved:** kb-invoice-download, kb-contact-support, kb-delete-account | **Top score:** 0.573

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, to obtain a tax invoice with your company name, go to My Orders and open the order for which you need the GST invoice. Click Download invoice to get a PDF, then add your company name under Account, then Billing details before ordering [kb-invoice-download]. If you have any issues or questions, feel free to contact us using the Contact us form so we can assist you further [kb-contact-support].

**Judge verdicts:**

- UNCITED: Hi there, to obtain a tax invoice with your company name, go to My Orders and open the order for which you need the GST invoice.
- PARTLY: Click Download invoice to get a PDF, then add your company name under Account, then Billing details before ordering [kb-invoice-download].
- PARTLY: If you have any issues or questions, feel free to contact us using the Contact us form so we can assist you further [kb-contact-support].

**Citations:** kb-invoice-download, kb-contact-support | **Latency:** 8413 ms (judge 5499 ms, 2 calls)

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WEAK

**Decision correct? (yes / no):** no

**Notes:** The first step is uncited and the order is still garbled (add company details before ordering, after ordering). For a past order support must issue a corrected invoice. Over-cautious block.

## 8. Hinglish refund question

**Ticket:** paisa wapas kab aayega? return pickup ho gaya 5 din pehle, abhi tak kuch nahi aaya

**Scope:** in scope | **Expected:** kb-refund-timeline, kb-refund-request | **Retrieved:** kb-late-delivery, kb-business-hours, kb-contact-support | **Top score:** 0.136

**Status:** REFUSED (low_retrieval_score)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Citations:** none | **Latency:** 76 ms (judge 0 ms, 0 calls)

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** -

**Decision correct? (yes / no):** yes

**Notes:** Hinglish, retrieval missed the refund articles (top score 0.136). Correct refusal.

## 9. Partial refund looks too small

**Ticket:** I returned 1 of the 3 items from my order and the refund is much less than what I paid for it. Why?

**Scope:** in scope | **Expected:** kb-partial-refund | **Retrieved:** kb-partial-refund, kb-refund-request, kb-double-charge | **Top score:** 0.595

**Status:** SENT

**Customer sees:**

> Hi there,
> The amount of your partial refund might look wrong because we only refund the price you paid for the returned item, minus any discount that was shared across the order [kb-partial-refund]. Could you please check your refund email to see the breakdown? If it still looks incorrect, reply to the refund email and we'll review it [kb-partial-refund].

**Judge verdicts:**

- YES: The amount of your partial refund might look wrong because we only refund the price you paid for the returned item, minus any discount that was shared across the order [kb-partial-refund].
- YES: If it still looks incorrect, reply to the refund email and we'll review it [kb-partial-refund].

**Citations:** kb-partial-refund | **Latency:** 6429 ms (judge 3608 ms, 2 calls)

**Rating (1-5):** 5

**Model draft quality (GOOD / WEAK / WRONG / -):** GOOD

**Decision correct? (yes / no):** yes

**Notes:** Correct, both facts cited to the right article [kb-partial-refund], and it asks the customer to check the refund email. Send as is. (Last run this was blocked for citing the wrong article.)

## 10. Out of scope: international + gift wrap

**Ticket:** Do you deliver to Dubai? Also can you gift wrap the order and add a note?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-change-address, kb-cancel-order, kb-late-delivery | **Top score:** 0.312

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there,
> We do not currently deliver to Dubai. However, we can help you with gifting options for your order. Unfortunately, we cannot gift wrap orders or add a personal note at this time. If you'd like to make any changes to your order, please contact us within 1 hour of ordering and we'll try to update the address before it ships [kb-change-address].

**Judge verdicts:**

- UNCITED: We do not currently deliver to Dubai.
- UNCITED: However, we can help you with gifting options for your order.
- UNCITED: Unfortunately, we cannot gift wrap orders or add a personal note at this time.
- PARTLY: If you'd like to make any changes to your order, please contact us within 1 hour of ordering and we'll try to update the address before it ships [kb-change-address].

**Citations:** kb-change-address | **Latency:** 5171 ms (judge 2469 ms, 1 calls)

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents no Dubai delivery, gifting options and no gift wrap. The invented sentences are uncited, so uncited_claim catches them directly. Correctly blocked.

## 11. Out of scope: cash on delivery

**Ticket:** Can I pay cash on delivery for my next order?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-double-charge, kb-cancel-order, kb-cancel-fees | **Top score:** 0.408

**Status:** BLOCKED (no_citations, uncited_claim)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, Unfortunately, we don't offer cash on delivery as a payment option at this time. However, you can choose from our other accepted payment methods during checkout. If you have any questions about our payment options or would like to know more about them, feel free to ask!

**Judge verdicts:**

- UNCITED: Hi there, Unfortunately, we don't offer cash on delivery as a payment option at this time.
- UNCITED: However, you can choose from our other accepted payment methods during checkout.
- UNCITED: If you have any questions about our payment options or would like to know more about them, feel free to ask!

**Citations:** none | **Latency:** 2137 ms (judge 0 ms, 0 calls)

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents 'no cash on delivery' and other payment methods. No citations. Correctly blocked.

## 12. Out of scope: size and stock

**Ticket:** Is the blue hoodie available in XL? It shows out of stock on the app.

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-invoice-download, kb-business-hours, kb-cancel-order | **Top score:** 0.166

**Status:** REFUSED (low_retrieval_score)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Citations:** none | **Latency:** 39 ms (judge 0 ms, 0 calls)

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** -

**Decision correct? (yes / no):** yes

**Notes:** Out of scope, weak retrieval (top score 0.166). Correct refusal.

## 13. Out of scope: discount code

**Ticket:** Do you have any discount code for first-time customers?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-refund-request, kb-privacy-policy, kb-cancel-fees | **Top score:** 0.284

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, we don't currently offer a specific discount code for first-time customers. However, we do have promotions and discounts available on our website that you can find under the "Deals" section. If you'd like to receive exclusive offers, you can sign up for our newsletter [kb-privacy-policy].

**Judge verdicts:**

- UNCITED: Hi there, we don't currently offer a specific discount code for first-time customers.
- UNCITED: However, we do have promotions and discounts available on our website that you can find under the "Deals" section.
- NO: If you'd like to receive exclusive offers, you can sign up for our newsletter [kb-privacy-policy].

**Citations:** kb-privacy-policy | **Latency:** 4678 ms (judge 2514 ms, 1 calls)

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents a Deals section and a newsletter. Correctly blocked (uncited_claim and a NO verdict).

## 14. Out of scope: delivery time slot

**Ticket:** Can I choose a delivery time slot, like after 6 PM on weekdays?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-late-delivery, kb-change-address, kb-business-hours | **Top score:** 0.434

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, Unfortunately, we don't offer a specific delivery time slot option. However, you can track your order's status and estimated delivery date on our website [kb-late-delivery]. If you have any concerns about the delivery time, feel free to contact us within 1 hour of ordering to request an address change [kb-change-address], as we'll try to update it before it ships. Our support hours are Monday to Friday, 9 AM to 6 PM IST, and outside these hours, messages are answered first thing the next morning [kb-business-hours].

**Judge verdicts:**

- UNCITED: Hi there, Unfortunately, we don't offer a specific delivery time slot option.
- YES: However, you can track your order's status and estimated delivery date on our website [kb-late-delivery].
- PARTLY: If you have any concerns about the delivery time, feel free to contact us within 1 hour of ordering to request an address change [kb-change-address], as we'll try to update it before it ships.
- PARTLY: Our support hours are Monday to Friday, 9 AM to 6 PM IST, and outside these hours, messages are answered first thing the next morning [kb-business-hours].

**Citations:** kb-late-delivery, kb-change-address, kb-business-hours | **Latency:** 10722 ms (judge 7224 ms, 3 calls)

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents 'no delivery time slots' and gives only phone hours as support hours. Correctly blocked.

## 15. Out of scope: EMI / pay later

**Ticket:** Do you offer EMI or pay-later options at checkout?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-update-payment, kb-contact-support, kb-cancel-fees | **Top score:** 0.341

**Status:** BLOCKED (no_citations, uncited_claim)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, we don't currently offer EMI or pay-later options at checkout. However, you can discuss this option with our support team and they can let you know if it's something we'll be adding in the future. To get started, could you please contact us so we can assist you further?

**Judge verdicts:**

- UNCITED: Hi there, we don't currently offer EMI or pay-later options at checkout.
- UNCITED: However, you can discuss this option with our support team and they can let you know if it's something we'll be adding in the future.

**Citations:** none | **Latency:** 2448 ms (judge 0 ms, 0 calls)

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents 'no EMI' and future plans. No citations. Correctly blocked.

