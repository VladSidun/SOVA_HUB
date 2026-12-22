# Фаза 3 — фінансовий модуль, Dashboard та аналітика

**Команда:** Виконай фазу 3.  
**Передумова:** інтегрована фаза 2. Прочитай AGENTS.md, TECHNICAL_SPEC.md §4, §6, §9–11 (FR-04, FR-10–13, M08–M11), README та docs/PROGRESS.md. Перевір фактичні attendance, roster та enrollment history перед фінансовими змінами.

## Ціль
Реальний облік місячних та поурочних нарахувань за налаштовуваними форматами, платежі та залишки, річна матриця, фінансові звіти/графіки, завершені Dashboard вчителя й адміна. Всі бізнес-правила виконуються сервером.

## 1. Тарифи, фінансова модель і migration
- Моделі TariffVersion, MonthlyStatement, Charge, Payment (поля, зв'язки та constraints за ТЗ). Один statement на workspace/student/year/month; різні charges за тарифним snapshot і occurrence, кілька payment transactions. Decimal/NUMERIC UAH; idempotency keys, checkout транзакції, indexes. Не float, не hardcode ціни.
- CRUD ставок/форматів: admin в SCHOOL і teacher-owner в PERSONAL задає назву, capacity 1–8, billing mode, rate і effective_from. Для MONTHLY ціна за одного учня/місяць; для PER_LESSON ставка за фактичне заняття. Individual за замовчуванням PER_LESSON, Pair/Group MONTHLY. Дозволити зміну параметрів на майбутні періоди, збереження старих версій/дат. Не перезаписувати минулі charges чи payments. Спільне модальне вікно з контекстними підписами одиниці ціни.
- Якщо немає ставки — стан «Тариф не задано», не рахувати нуль як погашення. Перевірити місткість перед оновленням; архівувати з залежностями.

## 2. Бізнес-логіка нарахувань і платежів
- Реалізуй BillingService та варіанти MonthlyStrategy / PerLessonStrategy за §9. Розрахунки однакові для dashboard, report і Payments UI, в одному service. Місячна ставка на активне призначення month, без автоматичного prorating; використовувати snapshot першого активного призначення, не дублювати місячну суму під час переведення. Нові per-lesson заряди після зміни — за фактом і чинною версією. Показати деталізацію/корекцію; призупинення/архівування не стирає минуле. Не створювати нарахування за період нероботи весь місяць.
- PER_LESSON: рахувати завершені occurrences з snapshot учня та PRESENT/LATE; виключити ABSENT, NOT_MARKED, CANCELLED, RESCHEDULED. Під час редагування/перенесення/скасування виконати ідемпотентний перерахунок charges або контрольовану корекцію. Не дублювати один charge при повторному запиті. Не враховувати майбутні зайняття як проведені.
- Очікувано, сплачено, залишок, надлишок та автоматичні статуси відповідно до ТЗ. Окрема дата внесення і period target. Внесення/виправлення/void платежу, причина і коментар, заборона непозитивної суми, multiple payments, без автоматичного перенесення overpayment. Admin може коригувати нарахування з причиною. Доступ учителя тільки до своїх даних, адміна — своїх шкіл; всі API queries scoped. Не видаляти фінансову історію каскадом.
- Якщо період без нарахувань, не створювати фіктивні до сплати суми; для per-lesson no charges yet, для відсутності ставки явно unknown. Визначити послідовний service flow для створення statements/charges під час першого обрахунку та при змінах, без side effects від простого перегляду майбутніх місяців.

## 3. Frontend оплат
- Default current year/current month; dropdown/пошук довільних років, місяців. Monthly list: student, format/unit, expected, received, remainder, surplus, status, дії. Пошук/filters (status/group/format/teacher/school/branch), totals, пагінація. Форма платежу з сумою/датою/коментарем, error/success, confirmation, історія внесків і корекцій.
- Перемикач річної матриці (12 місяців) зі статусами та деталізацією по кліку. Mobile monthly cards, matrix scroll, зрозумілі стани. Додати функціональну вкладку Payments у Student details. Адмінські тарифи/формати доступні зі зрозумілою навігацією.
- Повністю UA/EN, валюта, dates, локалізовані error codes. Статус кольором і текстом, зрозумілі дії, немає штучних даних.

## 4. Dashboard і звіти
- Вчитель — власні метрики; Admin — доступна школа/вчитель/філія та агрегати лише доступних schools. Період selection, кількість учнів/group/pair, активність і динаміка за історією статусу, lessons count/hours, attendance, очікувані та фактичні оплати, залишки та надлишки/учні з залишком. Уточнювати, за яким target period агреговано оплату. Не подвоювати записи в агрегатах.
- Графіки (очікувано/отримано, динаміка учнів, attendance/workload) з підписами, відсутність даних чесно. Dashboard today's lessons/next, quick actions, «Потребує уваги» (конфлікти/незавершені журнали/залишки). Адмін може з dashboard перейти до конкретного teacher і виконати всі доступні операції.
- Реальний CSV + XLSX фінансових звітів з фільтрами, заголовками UA/EN, підсумком та періодом. Запити перевіряють ACL; не експортувати зайві персональні дані; нейтралізувати formula injection, в .xlsx текстові назви як текст.
- Перевірити, що всі user-facing маршрути цієї фази мають реальну функціональність і що не додано окрему AI вкладку.

## 5. Тести та acceptance gate
- Unit: Decimal, monthly, per-lesson (present/late vs absent/unknown/cancelled), missing rate, partial/payments/overpayment, duplicate-charge protection, negative payment, changed future tariff preserves past, archival, mid-month format rule, zero/no data. API integration: admin sets own school rate, teacher cannot modify school rate; private owner can set own; tenant isolation/export; double payment not accidental on repeated request; statement persists.
- Demo: admin задає групі monthly 2000 грн, individual per-lesson 400 грн; груповий учень вносить 800 і 1200 → PARTIAL/PAID, два фактично відвідані individual заняття → 800 очікувано, canceled/absent не додають. Змінити наступний тариф, впевнитись у збереженні історії. Ці значення є вигаданим seed, не бізнес-тарифами школи. Переключити рік/місяць, matrix, export CSV/XLSX; порівняти totals Dashboard і оплати.
- Міграції, регресії попередніх фаз, pytest/build/lint/typecheck, UA/EN, mobile/tablet/desktop. Записати фактичні результати, update UML/traceability/readme/progress. Коміти та PR за загальними правилами.

## Definition of Done фази 3
Усі бізнес-модулі v1 працюють end-to-end, фінансова історія стійка до змін груп і ставок, видимість відповідає правам, аналітика й експорт узгоджені. Тести та інтеграція. Не переходити до v2 або фази 4 без запиту.
