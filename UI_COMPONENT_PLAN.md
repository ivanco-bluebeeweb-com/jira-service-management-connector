# Jira Service Management Connector — UI component plan

Источники: `Docs/session-notes/UI_COMPONENT_VOCABULARY.md`, `UI_INTERFACE_STANDARD.md`,
`concepts/panels.md`. Основано на функционале `jira-service-management-connector`.

## 0. Разница с IDEAL_ONBOARDING.md
Идеал предполагает мгновенную проверку через реальный вызов API прямо в форме подключения.
Реализация делает это тем же способом, что и другие token-based коннекторы портфеля —
`connect_jsm` сам выполняет пробный запрос (`/rest/api/3/myself`) перед сохранением, и
форма показывает результат через стандартный error/success путь `ui.Form`.

## 1. Компоненты

| Экран | Примитивы | Почему именно эти |
|---|---|---|
| Sidebar (left) | `ui.Stack`(v) + `ui.Text`(site label) + `ui.Divider` + `ui.Button`×4 (My requests/Queues/Approvals/Organizations) + `ui.Button`("App settings") | Без карточек, без дублирования инструкций. |
| Connect form (not connected) | `ui.Form` + labelled `ui.Input`×3 (site_url, email, api_token) + `ui.Button`("How do I get a token?" → help panel) | Один режим аутентификации — простая форма без переключателей. |
| Help panel | `ext.panel`(center_overlay=True) + `ui.Text`(шаги создания API-токена на id.atlassian.com) | Единственное место с инструкциями подключения. |
| My requests list (center, `center_overlay=True`) | `ui.Header` + `ui.Select`(status filter) + `ui.DataTable`(key/summary/status/SLA) + row action → detail | Табличный список для заявок. |
| Request detail | `ui.Stack`(v) + labelled `ui.Text`×N + `ui.Form`(add_request_comment: comment Textarea + public/internal `ui.Select`) | Явный переключатель public/internal — критично по онбордингу §6. |
| Approvals panel | `ui.DataTable`(request/decision requested by) + row actions `ui.Button`("Approve"/"Decline") | Явные raw actions, approve/decline с confirm. |
| Queues panel | `ui.Select`(queue picker) + `ui.DataTable`(issues in queue) | Queue browsing. |
| Organizations panel | `ui.DataTable`(name/users) | Read-focused list. |
| App settings | `ext.panel`(center_overlay=True) + список подключений + `ui.Button`("Disconnect") | Один источник настроек, без дублей. |

## 2. Формы: лейблы и плейсхолдеры (обязательное правило)
Каждый инпут подписан `ui.Text`(label) сверху, плейсхолдер контекстный:
- Site URL → `https://acme.atlassian.net`
- Email → `you@company.com`
- API token → `Paste your Atlassian API token`

Контейнер формы (`ui.Form`) растянут на всю ширину левого сайдбара (`align="stretch"`),
поля внутри тоже растянуты на всю ширину контейнера.

## 3. Не дублировать инструкции
Левый сайдбар НЕ содержит текстовых инструкций по получению токена — это исключительно
в help-панели (`jsm_connect_help`), вызываемой по кнопке.
