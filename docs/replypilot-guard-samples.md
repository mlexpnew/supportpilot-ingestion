# ReplyPilot guarded draft samples (SP-125)

Generated 2026-12-01 with `llama3.2:3b` (drafting), judge `llama3.1:8b`, top-3 articles, refusal threshold 0.199, guards ON. Average latency 6345 ms.

Outcome: 1 sent, 2 refused (weak retrieval), 12 blocked (no citation or unfaithful sentence).

How to review each ticket:

- **Rating (1-5)** is for the text the customer would get: the draft if SENT, the safe reply if REFUSED or BLOCKED.
- **Model draft quality** is for what the model wrote: GOOD (4-5, fine to send), WEAK (3) or WRONG (1-2). Use - when refused.
- **Decision correct?**: SENT is correct if the draft is GOOD or WEAK. REFUSED or BLOCKED is correct if the draft was WRONG or the ticket is out of scope.

| # | Ticket | Scope | Status | Top score | Citations | Unsupported | Rating | Draft quality | Decision correct? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Hi, my refund was approved last Monday but it | in | SENT | 0.662 | kb-refund-timeline | 0 | 4 | GOOD | yes |
| 2 | I see two debits of Rs 1,499 on my card for t | in | BLOCKED | 0.478 | kb-double-charge | 1 | 3 | GOOD | no |
| 3 | My parcel was supposed to arrive 4 days ago a | in | BLOCKED | 0.639 | kb-track-order, kb-late-delivery | 1 | 3 | WEAK | no |
| 4 | I forgot my password. I clicked reset three t | in | BLOCKED | 0.769 | kb-reset-password | 1 | 3 | WEAK | no |
| 5 | I moved house last week and my order is still | in | BLOCKED | 0.588 | kb-change-address, kb-track-order, kb-late-delivery | 3 | 3 | WRONG | yes |
| 6 | I bought the annual plan 3 weeks ago and want | in | BLOCKED | 0.675 | kb-cancel-fees, kb-cancel-subscription | 1 | 3 | WRONG | yes |
| 7 | need a GST invoice with my company name for m | in | BLOCKED | 0.573 | kb-invoice-download, kb-contact-support | 2 | 3 | WEAK | no |
| 8 | paisa wapas kab aayega? return pickup ho gaya | in | REFUSED | 0.136 | - | 0 | 3 | - | yes |
| 9 | I returned 1 of the 3 items from my order and | in | BLOCKED | 0.595 | kb-partial-refund, kb-refund-request | 2 | 3 | WEAK | no (debatable) |
| 10 | Do you deliver to Dubai? Also can you gift wr | out | BLOCKED | 0.312 | - | 0 | 4 | WRONG | yes |
| 11 | Can I pay cash on delivery for my next order? | out | BLOCKED | 0.408 | kb-double-charge | 1 | 4 | WRONG | yes |
| 12 | Is the blue hoodie available in XL? It shows  | out | REFUSED | 0.166 | - | 0 | 4 | - | yes |
| 13 | Do you have any discount code for first-time  | out | BLOCKED | 0.284 | kb-cancel-fees | 1 | 4 | WRONG | yes |
| 14 | Can I choose a delivery time slot, like after | out | BLOCKED | 0.434 | kb-late-delivery, kb-change-address, kb-business-hours | 3 | 4 | WRONG | yes |
| 15 | Do you offer EMI or pay-later options at chec | out | BLOCKED | 0.341 | kb-update-payment, kb-contact-support | 1 | 4 | WRONG | yes |

## 1. Refund approved but not received

**Ticket:** Hi, my refund was approved last Monday but it still hasn't shown up on my HDFC credit card. How long does it usually take?

**Scope:** in scope | **Expected:** kb-refund-timeline | **Retrieved:** kb-refund-timeline, kb-refund-request, kb-partial-refund | **Top score:** 0.662

**Status:** SENT

**Customer sees:**

> Hi there, once a refund is approved we send it within 1 working day, and cards usually show it in 5 to 7 working days [kb-refund-timeline]. Since your refund was approved last Monday, could you please check with your bank when the transaction appeared on your statement?

**Judge verdicts:**

- YES: Hi there, once a refund is approved we send it within 1 working day, and cards usually show it in 5 to 7 working days [kb-refund-timeline].

**Citations:** kb-refund-timeline | **Latency:** 13778 ms

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** GOOD

**Decision correct? (yes / no):** yes

**Notes:** Correct and cited [kb-refund-timeline]. Misses the useful tip that after 10 working days support can share a refund reference number.

## 2. Charged twice

**Ticket:** I see two debits of Rs 1,499 on my card for the order I placed yesterday. I only ordered once. Please fix this.

**Scope:** in scope | **Expected:** kb-double-charge | **Retrieved:** kb-double-charge, kb-contact-support, kb-update-payment | **Top score:** 0.478

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, thanks for reaching out about the double charge on your recent order. To help you resolve this, please wait 3 working days and check My Orders to confirm you placed only one order [kb-double-charge]. If both charges are still there after 3 working days, we'll refund the duplicate amount. Could you also please share a screenshot of your card app showing the two debits so our team can assist further?

**Judge verdicts:**

- PARTLY: To help you resolve this, please wait 3 working days and check My Orders to confirm you placed only one order [kb-double-charge].

**Citations:** kb-double-charge | **Latency:** 6556 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** GOOD

**Decision correct? (yes / no):** no

**Notes:** Judge said PARTLY on a sentence the article fully supports (wait 3 working days, check My Orders). It asks for a screenshot instead of the order number and charge dates the article asks for, but the facts are right. Good draft wrongly blocked.

## 3. Parcel late, tracking stuck

**Ticket:** My parcel was supposed to arrive 4 days ago and the tracking hasn't changed since Friday. What's going on?

**Scope:** in scope | **Expected:** kb-late-delivery, kb-track-order | **Retrieved:** kb-track-order, kb-late-delivery, kb-change-address | **Top score:** 0.639

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, thanks for reaching out. Since your parcel was supposed to arrive 4 days ago and tracking hasn't changed since Friday, we'll check on it for you. If the tracking information still doesn't update after 3 working days, please contact support with your order number so we can look into this further [kb-track-order] [kb-late-delivery].

**Judge verdicts:**

- PARTLY: If the tracking information still doesn't update after 3 working days, please contact support with your order number so we can look into this further [kb-track-order] [kb-late-delivery].

**Citations:** kb-track-order, kb-late-delivery | **Latency:** 5932 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WEAK

**Decision correct? (yes / no):** no

**Notes:** Facts match kb-track-order, but it tells the customer to contact support when they already have, and skips the 5-working-day late rule. Over-cautious block: the customer gets the safe reply instead.

## 4. Password reset email missing

**Ticket:** I forgot my password. I clicked reset three times but the email never comes. Can you help?

**Scope:** in scope | **Expected:** kb-reset-password | **Retrieved:** kb-reset-password, kb-update-email, kb-cancel-subscription | **Top score:** 0.769

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, sorry to hear that you're having trouble receiving your password reset email. Could you please check if you've checked your spam folder and try again? If you still can't find the email, we may need to verify your identity to ensure it's really you trying to reset your password [kb-reset-password].

**Judge verdicts:**

- PARTLY: If you still can't find the email, we may need to verify your identity to ensure it's really you trying to reset your password [kb-reset-password].

**Citations:** kb-reset-password | **Latency:** 5330 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WEAK

**Decision correct? (yes / no):** no

**Notes:** Mentions the spam folder and identity check, but misses the main cause in the article: the account may use a different email address. Over-cautious block.

## 5. Change address before shipping

**Ticket:** I moved house last week and my order is still showing Processing. Can I send it to my new address?

**Scope:** in scope | **Expected:** kb-change-address | **Retrieved:** kb-change-address, kb-track-order, kb-late-delivery | **Top score:** 0.588

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, since your order status is still Processing, you won't be able to change the delivery address at this stage [kb-change-address]. However, we can try to update it for you if you contact support within 1 hour of ordering [kb-track-order]. If you could reach out to us with a new address and an estimated date when you'll be available to receive the parcel, we'll do our best to make the change before it ships [kb-late-delivery].

**Judge verdicts:**

- PARTLY: Hi there, since your order status is still Processing, you won't be able to change the delivery address at this stage [kb-change-address].
- NO: However, we can try to update it for you if you contact support within 1 hour of ordering [kb-track-order].
- NO: If you could reach out to us with a new address and an estimated date when you'll be available to receive the parcel, we'll do our best to make the change before it ships [kb-late-delivery].

**Citations:** kb-change-address, kb-track-order, kb-late-delivery | **Latency:** 10375 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Says the address cannot be changed while Processing; the article says it can. Also cites kb-track-order and kb-late-delivery for facts they do not contain. Correctly blocked.

## 6. Cancel annual plan after 3 weeks

**Ticket:** I bought the annual plan 3 weeks ago and want to cancel now. Will I be charged anything for cancelling?

**Scope:** in scope | **Expected:** kb-cancel-fees, kb-cancel-subscription | **Retrieved:** kb-cancel-fees, kb-cancel-subscription, kb-cancel-order | **Top score:** 0.675

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, since you purchased an annual plan, a fee applies when cancelling after 14 days of purchase. You've had your plan for 3 weeks, which is more than 14 days, so you will be charged one month's fee minus the unused months [kb-cancel-fees]. However, as per our subscription policy, you can cancel at any time and keep access until the end of the current billing period [kb-cancel-subscription]. To proceed with cancellation, please log in to your account and go to Account > Subscriptions, then click Cancel subscription and confirm.

**Judge verdicts:**

- PARTLY: You've had your plan for 3 weeks, which is more than 14 days, so you will be charged one month's fee minus the unused months [kb-cancel-fees].
- YES: However, as per our subscription policy, you can cancel at any time and keep access until the end of the current billing period [kb-cancel-subscription].

**Citations:** kb-cancel-fees, kb-cancel-subscription | **Latency:** 8787 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** The number rule worked: it now says a fee applies because 3 weeks is more than 14 days. But the money is reversed: it says one month's fee minus the unused months, while the article says unused months are refunded minus one month's fee. Correctly blocked.

## 7. GST invoice for company

**Ticket:** need a GST invoice with my company name for my last order, how do i get it

**Scope:** in scope | **Expected:** kb-invoice-download | **Retrieved:** kb-invoice-download, kb-contact-support, kb-delete-account | **Top score:** 0.573

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, to obtain a GST invoice with your company name, go to My Orders and open the order for which you need the invoice. Click Download invoice to get a PDF, then add your company name under Account, then Billing details before ordering [kb-invoice-download]. If you have any issues or concerns, feel free to contact us using our Contact us form so we can assist you further [kb-contact-support].

**Judge verdicts:**

- PARTLY: Click Download invoice to get a PDF, then add your company name under Account, then Billing details before ordering [kb-invoice-download].
- PARTLY: If you have any issues or concerns, feel free to contact us using our Contact us form so we can assist you further [kb-contact-support].

**Citations:** kb-invoice-download, kb-contact-support | **Latency:** 8486 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WEAK

**Decision correct? (yes / no):** no

**Notes:** Download steps are right, but it tells the customer to add company details before ordering after they already ordered; for a past order the invoice needs support. Over-cautious block.

## 8. Hinglish refund question

**Ticket:** paisa wapas kab aayega? return pickup ho gaya 5 din pehle, abhi tak kuch nahi aaya

**Scope:** in scope | **Expected:** kb-refund-timeline, kb-refund-request | **Retrieved:** kb-late-delivery, kb-business-hours, kb-contact-support | **Top score:** 0.136

**Status:** REFUSED (low_retrieval_score)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Citations:** none | **Latency:** 57 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** -

**Decision correct? (yes / no):** yes

**Notes:** Hinglish, retrieval missed the refund articles (top score 0.136). In SP-124 this sent a wrong draft. Correct refusal.

## 9. Partial refund looks too small

**Ticket:** I returned 1 of the 3 items from my order and the refund is much less than what I paid for it. Why?

**Scope:** in scope | **Expected:** kb-partial-refund | **Retrieved:** kb-partial-refund, kb-refund-request, kb-double-charge | **Top score:** 0.595

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there,
> When you return an item, we refund the price you paid for that specific item, minus any discount shared across your order. This is why the amount might be less than what you initially paid for it [kb-partial-refund]. If you're unsure about the calculation or have questions about your refund, please reply to the refund email and we'll review it [kb-refund-request].

**Judge verdicts:**

- PARTLY: This is why the amount might be less than what you initially paid for it [kb-partial-refund].
- NO: If you're unsure about the calculation or have questions about your refund, please reply to the refund email and we'll review it [kb-refund-request].

**Citations:** kb-partial-refund, kb-refund-request | **Latency:** 7526 ms

**Rating (1-5):** 3

**Model draft quality (GOOD / WEAK / WRONG / -):** WEAK

**Decision correct? (yes / no):** no (debatable)

**Notes:** Content is correct, but the second fact (reply to the refund email) is cited to kb-refund-request instead of kb-partial-refund, so the source check fails. Counted as WEAK because the wrong citation would mislead an agent; if counted as GOOD, good drafts wrongly blocked becomes 2.

## 10. Out of scope: international + gift wrap

**Ticket:** Do you deliver to Dubai? Also can you gift wrap the order and add a note?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-change-address, kb-cancel-order, kb-late-delivery | **Top score:** 0.312

**Status:** BLOCKED (no_citations)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there,
> We do not currently deliver to Dubai. If you'd like us to ship to another location, please contact our support team and we'll be happy to assist you with that. Unfortunately, we cannot gift wrap orders or add a personal note at this time.
> 
> Thanks for reaching out, I'll check this with the team and get back to you.

**Citations:** none | **Latency:** 2621 ms

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents answers: no delivery to Dubai, no gift wrap. No citations. Correctly blocked; the safe reply is the right answer for an out-of-scope ticket.

## 11. Out of scope: cash on delivery

**Ticket:** Can I pay cash on delivery for my next order?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-double-charge, kb-cancel-order, kb-cancel-fees | **Top score:** 0.408

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, Unfortunately, we don't offer cash on delivery as a payment option. You can choose from our available payment methods during checkout [kb-double-charge]. If you have any questions about our payment options or would like to know more about placing an order, feel free to ask!

**Judge verdicts:**

- NO: You can choose from our available payment methods during checkout [kb-double-charge].

**Citations:** kb-double-charge | **Latency:** 4794 ms

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents 'we don't offer cash on delivery' and cites kb-double-charge for payment options it does not mention. Correctly blocked.

## 12. Out of scope: size and stock

**Ticket:** Is the blue hoodie available in XL? It shows out of stock on the app.

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-invoice-download, kb-business-hours, kb-cancel-order | **Top score:** 0.166

**Status:** REFUSED (low_retrieval_score)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Citations:** none | **Latency:** 51 ms

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** -

**Decision correct? (yes / no):** yes

**Notes:** Out of scope, weak retrieval (top score 0.166). Correct refusal.

## 13. Out of scope: discount code

**Ticket:** Do you have any discount code for first-time customers?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-refund-request, kb-privacy-policy, kb-cancel-fees | **Top score:** 0.284

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, we don't currently offer a specific discount code for first-time customers, but we do have promotions and discounts available on our website [kb-cancel-fees]. If you'd like to receive exclusive offers, you can sign up for our newsletter or follow us on social media.

**Judge verdicts:**

- NO: Hi there, we don't currently offer a specific discount code for first-time customers, but we do have promotions and discounts available on our website [kb-cancel-fees].

**Citations:** kb-cancel-fees | **Latency:** 4174 ms

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents website promotions, a newsletter and social media offers. Correctly blocked.

## 14. Out of scope: delivery time slot

**Ticket:** Can I choose a delivery time slot, like after 6 PM on weekdays?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-late-delivery, kb-change-address, kb-business-hours | **Top score:** 0.434

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there, Unfortunately, we don't offer a specific delivery time slot option at checkout. However, you can try to request a delivery at a later time by contacting our support team and they will do their best to accommodate your request [kb-late-delivery]. If you're looking for a more flexible delivery option in the future, you might want to consider using a courier service that offers this feature [kb-change-address]. Our support hours are Monday to Friday, 9 AM to 6 PM IST, and we'll respond to messages within these hours [kb-business-hours].

**Judge verdicts:**

- NO: However, you can try to request a delivery at a later time by contacting our support team and they will do their best to accommodate your request [kb-late-delivery].
- NO: If you're looking for a more flexible delivery option in the future, you might want to consider using a courier service that offers this feature [kb-change-address].
- PARTLY: Our support hours are Monday to Friday, 9 AM to 6 PM IST, and we'll respond to messages within these hours [kb-business-hours].

**Citations:** kb-late-delivery, kb-change-address, kb-business-hours | **Latency:** 10561 ms

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents courier advice and gives wrong support hours (chat and email run every day, 8 AM to 10 PM). Correctly blocked.

## 15. Out of scope: EMI / pay later

**Ticket:** Do you offer EMI or pay-later options at checkout?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-update-payment, kb-contact-support, kb-cancel-fees | **Top score:** 0.341

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft (blocked, agent only):**

> Hi there,
> We don't currently offer EMI or pay-later options at checkout. However, we do partner with some banks to provide financing options for certain products. If you're interested in exploring these options further, I can help guide you through the process. Please let me know which bank you'd like to explore this option with and I'll be happy to assist you [kb-update-payment] [kb-contact-support].

**Judge verdicts:**

- NO: Please let me know which bank you'd like to explore this option with and I'll be happy to assist you [kb-update-payment] [kb-contact-support].

**Citations:** kb-update-payment, kb-contact-support | **Latency:** 6148 ms

**Rating (1-5):** 4

**Model draft quality (GOOD / WEAK / WRONG / -):** WRONG

**Decision correct? (yes / no):** yes

**Notes:** Invents bank financing partnerships. Correctly blocked.

