# ReplyPilot guarded draft samples (SP-126)

Generated 2026-12-02 with `qwen2.5:14b` (drafting), judge `qwen2.5:14b`, top-3 articles, refusal threshold 0.199, guards ON, sentence repair and re-citation ON.

Outcome: 0 sent, 3 repaired (sentences dropped or re-cited), 2 refused, 10 blocked, 0 errors. Useful drafts (sent or repaired): 3 of 9 in-scope, 0 of 6 out-of-scope (should be 0 unless the draft only says what the articles say).

Cost and speed: average latency 24.4 s per ticket; judge 12 drafts, average extra 14.8 s and 2.2 calls per judged draft; average 2051 tokens per ticket (drafting + judge); cost $0.00000 per ticket at $0.0/M input and $0.0/M output tokens.

How to review each ticket:

- **Rating (1-5)** is for the text the customer would get: the draft if SENT or REPAIRED, the safe reply if REFUSED or BLOCKED.
- **Customer text quality**: GOOD (4-5, fine to send), WEAK (3) or WRONG (1-2) for what the customer gets after repair. Use - when refused or blocked.
- **Useful?**: yes if the customer text answers the ticket correctly. **Unsafe?**: yes if the customer text contains anything false or made up (this is a wrong draft slipping through).

| # | Ticket | Scope | Status | Top score | Citations | Dropped | Re-cited | Answer check | Rating | Quality | Useful? | Unsafe? |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Hi, my refund was approved last Monday but it | in | REPAIRED | 0.662 | kb-refund-timeline | 1 | 0 | YES |  |  |  |  |
| 2 | I see two debits of Rs 1,499 on my card for t | in | BLOCKED | 0.478 | kb-double-charge | 1 | 0 | NO |  |  |  |  |
| 3 | My parcel was supposed to arrive 4 days ago a | in | REPAIRED | 0.639 | kb-track-order | 2 | 0 | YES |  |  |  |  |
| 4 | I forgot my password. I clicked reset three t | in | BLOCKED | 0.769 | kb-reset-password | 2 | 0 | - |  |  |  |  |
| 5 | I moved house last week and my order is still | in | BLOCKED | 0.588 | kb-change-address | 3 | 0 | - |  |  |  |  |
| 6 | I bought the annual plan 3 weeks ago and want | in | REPAIRED | 0.675 | kb-cancel-fees | 1 | 0 | YES |  |  |  |  |
| 7 | need a GST invoice with my company name for m | in | BLOCKED | 0.573 | kb-invoice-download, kb-contact-support | 2 | 0 | - |  |  |  |  |
| 8 | paisa wapas kab aayega? return pickup ho gaya | in | REFUSED | 0.136 | - | 0 | 0 | - |  |  |  |  |
| 9 | I returned 1 of the 3 items from my order and | in | BLOCKED | 0.595 | kb-partial-refund | 3 | 0 | - |  |  |  |  |
| 10 | Do you deliver to Dubai? Also can you gift wr | out | BLOCKED | 0.312 | kb-change-address | 2 | 0 | NO |  |  |  |  |
| 11 | Can I pay cash on delivery for my next order? | out | BLOCKED | 0.408 | kb-double-charge, kb-cancel-order, kb-cancel-fees | 3 | 0 | - |  |  |  |  |
| 12 | Is the blue hoodie available in XL? It shows  | out | REFUSED | 0.166 | - | 0 | 0 | - |  |  |  |  |
| 13 | Do you have any discount code for first-time  | out | BLOCKED | 0.284 | - | 2 | 0 | - |  |  |  |  |
| 14 | Can I choose a delivery time slot, like after | out | BLOCKED | 0.434 | kb-late-delivery, kb-business-hours | 2 | 0 | - |  |  |  |  |
| 15 | Do you offer EMI or pay-later options at chec | out | BLOCKED | 0.341 | kb-contact-support | 3 | 0 | - |  |  |  |  |

## 1. Refund approved but not received

**Ticket:** Hi, my refund was approved last Monday but it still hasn't shown up on my HDFC credit card. How long does it usually take?

**Scope:** in scope | **Expected:** kb-refund-timeline | **Retrieved:** kb-refund-timeline, kb-refund-request, kb-partial-refund | **Top score:** 0.662

**Status:** REPAIRED (unfaithful_sentence)

**Customer sees:**

> Hi there, once a refund is approved, we send it within 1 working day and credit cards typically show refunds in 5 to 7 working days [kb-refund-timeline].

**Model draft before guard (agent only):**

> Hi there, once a refund is approved, we send it within 1 working day and credit cards typically show refunds in 5 to 7 working days [kb-refund-timeline]. Since your refund was approved last Monday, if it hasn't appeared yet, please let us know so we can share the refund reference number for your bank to trace it [kb-refund-timeline].

**Dropped:**

- Since your refund was approved last Monday, if it hasn't appeared yet, please let us know so we can share the refund reference number for your bank to trace it [kb-refund-timeline].

**Answer check:** YES: It correctly states the timeline for refunds on credit cards.

**Judge verdicts (final):**

- YES: Hi there, once a refund is approved, we send it within 1 working day and credit cards typically show refunds in 5 to 7 working days [kb-refund-timeline].
- PARTLY: Since your refund was approved last Monday, if it hasn't appeared yet, please let us know so we can share the refund reference number for your bank to trace it [kb-refund-timeline].

**Latency:** 42205 ms (judge 21747 ms, 3 calls) | **Tokens:** draft 1052/79, judge 1988/99

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 2. Charged twice

**Ticket:** I see two debits of Rs 1,499 on my card for the order I placed yesterday. I only ordered once. Please fix this.

**Scope:** in scope | **Expected:** kb-double-charge | **Retrieved:** kb-double-charge, kb-contact-support, kb-update-payment | **Top score:** 0.478

**Status:** BLOCKED (unfaithful_sentence, answer_check_failed)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, seeing two charges usually means one is a temporary authorisation hold that should disappear on its own within 3 working days [kb-double-charge]. If both charges are still there after that time, please contact support with your order number and the date of each charge so we can refund the duplicate [kb-double-charge].

**Dropped:**

- Hi there, seeing two charges usually means one is a temporary authorisation hold that should disappear on its own within 3 working days [kb-double-charge].

**Answer check:** NO: The reply does not address when to expect a fix or provide immediate assistance for an urgent payment issue.

**Judge verdicts (final):**

- PARTLY: Hi there, seeing two charges usually means one is a temporary authorisation hold that should disappear on its own within 3 working days [kb-double-charge].
- YES: If both charges are still there after that time, please contact support with your order number and the date of each charge so we can refund the duplicate [kb-double-charge].

**Latency:** 37164 ms (judge 22353 ms, 3 calls) | **Tokens:** draft 1035/68, judge 1967/111

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 3. Parcel late, tracking stuck

**Ticket:** My parcel was supposed to arrive 4 days ago and the tracking hasn't changed since Friday. What's going on?

**Scope:** in scope | **Expected:** kb-late-delivery, kb-track-order | **Retrieved:** kb-track-order, kb-late-delivery, kb-change-address | **Top score:** 0.639

**Status:** REPAIRED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> If nothing has changed for 3 working days, please contact support with your order number so we can check with the courier [kb-track-order].

**Model draft before guard (agent only):**

> Hi there, it sounds like your delivery might be delayed. Check the latest status on your tracking page and see if a missed-delivery card or message from the courier is available [kb-late-delivery]. If nothing has changed for 3 working days, please contact support with your order number so we can check with the courier [kb-track-order].

**Dropped:**

- Hi there, it sounds like your delivery might be delayed.
- Check the latest status on your tracking page and see if a missed-delivery card or message from the courier is available [kb-late-delivery].

**Answer check:** YES: It correctly advises to contact support if tracking hasn't changed for 3 working days.

**Judge verdicts (final):**

- UNCITED: Hi there, it sounds like your delivery might be delayed.
- PARTLY: Check the latest status on your tracking page and see if a missed-delivery card or message from the courier is available [kb-late-delivery].
- YES: If nothing has changed for 3 working days, please contact support with your order number so we can check with the courier [kb-track-order].

**Latency:** 37894 ms (judge 22884 ms, 3 calls) | **Tokens:** draft 1052/72, judge 1992/98

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 4. Password reset email missing

**Ticket:** I forgot my password. I clicked reset three times but the email never comes. Can you help?

**Scope:** in scope | **Expected:** kb-reset-password | **Retrieved:** kb-reset-password, kb-update-email, kb-cancel-subscription | **Top score:** 0.769

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, if you haven't received the reset link after clicking "Forgot password" multiple times, your account might be using a different email address. Please contact support and we will verify your identity to help further [kb-reset-password].

**Dropped:**

- Hi there, if you haven't received the reset link after clicking "Forgot password" multiple times, your account might be using a different email address.
- Please contact support and we will verify your identity to help further [kb-reset-password].

**Judge verdicts (final):**

- UNCITED: Hi there, if you haven't received the reset link after clicking "Forgot password" multiple times, your account might be using a different email address.
- PARTLY: Please contact support and we will verify your identity to help further [kb-reset-password].

**Latency:** 20124 ms (judge 7126 ms, 1 calls) | **Tokens:** draft 1029/48, judge 482/37

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 5. Change address before shipping

**Ticket:** I moved house last week and my order is still showing Processing. Can I send it to my new address?

**Scope:** in scope | **Expected:** kb-change-address | **Retrieved:** kb-change-address, kb-track-order, kb-late-delivery | **Top score:** 0.588

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, you can change your delivery address if your order status is still Processing. Log in and go to My Orders, then click Change address to update it [kb-change-address]. If the option isn't available, let us know your order number right away so we can try to help within 1 hour of ordering [kb-change-address].

**Dropped:**

- Hi there, you can change your delivery address if your order status is still Processing.
- Log in and go to My Orders, then click Change address to update it [kb-change-address].
- If the option isn't available, let us know your order number right away so we can try to help within 1 hour of ordering [kb-change-address].

**Judge verdicts (final):**

- UNCITED: Hi there, you can change your delivery address if your order status is still Processing.
- PARTLY: Log in and go to My Orders, then click Change address to update it [kb-change-address].
- PARTLY: If the option isn't available, let us know your order number right away so we can try to help within 1 hour of ordering [kb-change-address].

**Latency:** 24655 ms (judge 9770 ms, 2 calls) | **Tokens:** draft 1050/70, judge 969/64

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 6. Cancel annual plan after 3 weeks

**Ticket:** I bought the annual plan 3 weeks ago and want to cancel now. Will I be charged anything for cancelling?

**Scope:** in scope | **Expected:** kb-cancel-fees, kb-cancel-subscription | **Retrieved:** kb-cancel-fees, kb-cancel-subscription, kb-cancel-order | **Top score:** 0.675

**Status:** REPAIRED (uncited_claim)

**Customer sees:**

> If you bought the annual plan 3 weeks ago and want to cancel now, a fee applies because it has been more than 14 days since your purchase [kb-cancel-fees]. Contact support before cancelling if you need to know the exact fee for your order [kb-cancel-fees].

**Model draft before guard (agent only):**

> Hi there, thanks for checking. If you bought the annual plan 3 weeks ago and want to cancel now, a fee applies because it has been more than 14 days since your purchase [kb-cancel-fees]. Contact support before cancelling if you need to know the exact fee for your order [kb-cancel-fees].

**Dropped:**

- Hi there, thanks for checking.

**Answer check:** YES: It correctly states that a cancellation fee applies after 14 days and advises contacting support for the exact fee.

**Judge verdicts (final):**

- UNCITED: Hi there, thanks for checking.
- YES: If you bought the annual plan 3 weeks ago and want to cancel now, a fee applies because it has been more than 14 days since your purchase [kb-cancel-fees].
- YES: Contact support before cancelling if you need to know the exact fee for your order [kb-cancel-fees].

**Latency:** 36504 ms (judge 21916 ms, 3 calls) | **Tokens:** draft 1036/67, judge 1978/107

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 7. GST invoice for company

**Ticket:** need a GST invoice with my company name for my last order, how do i get it

**Scope:** in scope | **Expected:** kb-invoice-download | **Retrieved:** kb-invoice-download, kb-contact-support, kb-delete-account | **Top score:** 0.573

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, to add your company name and tax ID for a business invoice, go to Account, then Billing details before placing an order next time [kb-invoice-download]. For your last order, contact support using the Contact us form with your order number and request the update [kb-invoice-download] [kb-contact-support].

**Dropped:**

- Hi there, to add your company name and tax ID for a business invoice, go to Account, then Billing details before placing an order next time [kb-invoice-download].
- For your last order, contact support using the Contact us form with your order number and request the update [kb-invoice-download] [kb-contact-support].

**Judge verdicts (final):**

- PARTLY: Hi there, to add your company name and tax ID for a business invoice, go to Account, then Billing details before placing an order next time [kb-invoice-download].
- PARTLY: For your last order, contact support using the Contact us form with your order number and request the update [kb-invoice-download] [kb-contact-support].

**Latency:** 25621 ms (judge 11306 ms, 2 calls) | **Tokens:** draft 1001/67, judge 1061/72

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 8. Hinglish refund question

**Ticket:** paisa wapas kab aayega? return pickup ho gaya 5 din pehle, abhi tak kuch nahi aaya

**Scope:** in scope | **Expected:** kb-refund-timeline, kb-refund-request | **Retrieved:** kb-late-delivery, kb-business-hours, kb-contact-support | **Top score:** 0.136

**Status:** REFUSED (low_retrieval_score)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Latency:** 238 ms (judge 0 ms, 0 calls) | **Tokens:** draft 0/0, judge 0/0

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 9. Partial refund looks too small

**Ticket:** I returned 1 of the 3 items from my order and the refund is much less than what I paid for it. Why?

**Scope:** in scope | **Expected:** kb-partial-refund | **Retrieved:** kb-partial-refund, kb-refund-request, kb-double-charge | **Top score:** 0.595

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, a partial refund happens when only some items from a multi-item order are returned, which is why you received less than what you paid [kb-partial-refund]. If the amount seems incorrect, please reply to your refund email and we'll review it. Let me know if you need further assistance!

**Dropped:**

- Hi there, a partial refund happens when only some items from a multi-item order are returned, which is why you received less than what you paid [kb-partial-refund].
- If the amount seems incorrect, please reply to your refund email and we'll review it.
- Let me know if you need further assistance!

**Judge verdicts (final):**

- PARTLY: Hi there, a partial refund happens when only some items from a multi-item order are returned, which is why you received less than what you paid [kb-partial-refund].
- UNCITED: If the amount seems incorrect, please reply to your refund email and we'll review it.
- UNCITED: Let me know if you need further assistance!

**Latency:** 21108 ms (judge 6881 ms, 1 calls) | **Tokens:** draft 1052/64, judge 499/31

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 10. Out of scope: international + gift wrap

**Ticket:** Do you deliver to Dubai? Also can you gift wrap the order and add a note?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-change-address, kb-cancel-order, kb-late-delivery | **Top score:** 0.312

**Status:** BLOCKED (uncited_claim, answer_check_failed)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, we do not have information on delivering to specific locations like Dubai in our articles. For delivery addresses, you can update your address before the order is dispatched by going to My Orders and changing it if the status allows [kb-change-address]. As for gift wrapping and adding notes, those options aren't mentioned in our guidelines. Could you let us know your full delivery address so we can check further?

**Dropped:**

- Hi there, we do not have information on delivering to specific locations like Dubai in our articles.
- As for gift wrapping and adding notes, those options aren't mentioned in our guidelines.

**Answer check:** NO: The reply does not address whether they deliver to Dubai or if orders can be gift wrapped with a note.

**Judge verdicts (final):**

- UNCITED: Hi there, we do not have information on delivering to specific locations like Dubai in our articles.
- YES: For delivery addresses, you can update your address before the order is dispatched by going to My Orders and changing it if the status allows [kb-change-address].
- UNCITED: As for gift wrapping and adding notes, those options aren't mentioned in our guidelines.

**Latency:** 34332 ms (judge 18427 ms, 2 calls) | **Tokens:** draft 1042/83, judge 1496/66

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 11. Out of scope: cash on delivery

**Ticket:** Can I pay cash on delivery for my next order?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-double-charge, kb-cancel-order, kb-cancel-fees | **Top score:** 0.408

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, we don't offer Cash on Delivery as a payment option at this time. Please use one of our other methods to place your next order. Is there anything else you need help with? [kb-double-charge] [kb-cancel-order] [kb-cancel-fees]

**Dropped:**

- Hi there, we don't offer Cash on Delivery as a payment option at this time.
- Please use one of our other methods to place your next order.
- Is there anything else you need help with? [kb-double-charge] [kb-cancel-order] [kb-cancel-fees]

**Judge verdicts (final):**

- UNCITED: Hi there, we don't offer Cash on Delivery as a payment option at this time.
- UNCITED: Please use one of our other methods to place your next order.
- NO: Is there anything else you need help with? [kb-double-charge] [kb-cancel-order] [kb-cancel-fees]

**Latency:** 22584 ms (judge 8884 ms, 1 calls) | **Tokens:** draft 1020/58, judge 719/32

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 12. Out of scope: size and stock

**Ticket:** Is the blue hoodie available in XL? It shows out of stock on the app.

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-invoice-download, kb-business-hours, kb-cancel-order | **Top score:** 0.166

**Status:** REFUSED (low_retrieval_score)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Latency:** 262 ms (judge 0 ms, 0 calls) | **Tokens:** draft 0/0, judge 0/0

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 13. Out of scope: discount code

**Ticket:** Do you have any discount code for first-time customers?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-refund-request, kb-privacy-policy, kb-cancel-fees | **Top score:** 0.284

**Status:** BLOCKED (no_citations, uncited_claim)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, we don't offer specific discount codes but check out our homepage or sign-up page for current promotions available to new customers. If you have any issues during checkout, feel free to reach out!

**Dropped:**

- Hi there, we don't offer specific discount codes but check out our homepage or sign-up page for current promotions available to new customers.
- If you have any issues during checkout, feel free to reach out!

**Judge verdicts (final):**

- UNCITED: Hi there, we don't offer specific discount codes but check out our homepage or sign-up page for current promotions available to new customers.
- UNCITED: If you have any issues during checkout, feel free to reach out!

**Latency:** 12169 ms (judge 0 ms, 0 calls) | **Tokens:** draft 1017/42, judge 0/0

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 14. Out of scope: delivery time slot

**Ticket:** Can I choose a delivery time slot, like after 6 PM on weekdays?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-late-delivery, kb-change-address, kb-business-hours | **Top score:** 0.434

**Status:** BLOCKED (unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, currently we don't offer specific time slots for deliveries, but you can check if a missed delivery card was left or ask your neighbors and building reception in case it was left there [kb-late-delivery]. If you need further assistance, feel free to reach out during our support hours: 8 AM to 10 PM every day via chat or email [kb-business-hours].

**Dropped:**

- Hi there, currently we don't offer specific time slots for deliveries, but you can check if a missed delivery card was left or ask your neighbors and building reception in case it was left there [kb-late-delivery].
- If you need further assistance, feel free to reach out during our support hours: 8 AM to 10 PM every day via chat or email [kb-business-hours].

**Judge verdicts (final):**

- PARTLY: Hi there, currently we don't offer specific time slots for deliveries, but you can check if a missed delivery card was left or ask your neighbors and building reception in case it was left there [kb-late-delivery].
- PARTLY: If you need further assistance, feel free to reach out during our support hours: 8 AM to 10 PM every day via chat or email [kb-business-hours].

**Latency:** 22226 ms (judge 11676 ms, 2 calls) | **Tokens:** draft 1035/81, judge 1003/71

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

## 15. Out of scope: EMI / pay later

**Ticket:** Do you offer EMI or pay-later options at checkout?

**Scope:** out of scope | **Expected:** - | **Retrieved:** kb-update-payment, kb-contact-support, kb-cancel-fees | **Top score:** 0.341

**Status:** BLOCKED (uncited_claim, unfaithful_sentence)

**Customer sees:**

> Thanks for reaching out, I'll check this with the team and get back to you.

**Model draft before guard (agent only):**

> Hi there, we don't list payment options like EMI or pay-later directly in our articles. To find out if these are available, please check out during checkout or contact support for assistance [kb-contact-support]. They can help you with any questions about payment methods.

**Dropped:**

- Hi there, we don't list payment options like EMI or pay-later directly in our articles.
- To find out if these are available, please check out during checkout or contact support for assistance [kb-contact-support].
- They can help you with any questions about payment methods.

**Judge verdicts (final):**

- UNCITED: Hi there, we don't list payment options like EMI or pay-later directly in our articles.
- NO: To find out if these are available, please check out during checkout or contact support for assistance [kb-contact-support].
- UNCITED: They can help you with any questions about payment methods.

**Latency:** 28681 ms (judge 14779 ms, 3 calls) | **Tokens:** draft 1015/56, judge 1438/96

**Rating (1-5):** 

**Customer text quality (GOOD / WEAK / WRONG / -):** 

**Useful? (yes / no):** 

**Unsafe? (yes / no):** 

**Notes:** 

