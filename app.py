from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from storage import QuestionInput, SurveyStorage

storage = SurveyStorage()


def page(title: str, body: str) -> str:
    return f"""
    <html lang='ru'>
      <head>
        <meta charset='utf-8'/>
        <meta name='viewport' content='width=device-width, initial-scale=1'/>
        <title>{escape(title)}</title>
        <style>
          :root {{
            --bg: #0b1020;
            --surface: #111830;
            --surface-2: #151f3f;
            --text: #eef3ff;
            --muted: #a8b6d8;
            --primary: #6c8cff;
            --primary-2: #4f73ff;
            --ok: #17c964;
            --warn: #f5a524;
            --danger: #f31260;
            --line: #273357;
          }}

          * {{ box-sizing: border-box; }}
          body {{
            font-family: Inter, Segoe UI, Roboto, Arial, sans-serif;
            max-width: 1120px;
            margin: 0 auto;
            padding: 1.2rem;
            color: var(--text);
            background: radial-gradient(circle at 15% -10%, #1e2c57 0%, var(--bg) 40%), var(--bg);
          }}

          .hero {{
            background: linear-gradient(135deg, rgba(108,140,255,.25), rgba(79,115,255,.08));
            border: 1px solid var(--line);
            border-radius: 18px;
            padding: 1.2rem 1.3rem;
            margin: .4rem 0 1rem;
            box-shadow: 0 10px 30px rgba(0,0,0,.25);
          }}

          h1, h2, h3 {{ margin: .25rem 0 .8rem; }}
          h1 {{ font-size: 1.65rem; }}
          h2 {{ font-size: 1.2rem; }}
          p {{ margin: .35rem 0; }}

          .grid {{ display: grid; grid-template-columns: 1.15fr .85fr; gap: 1rem; }}
          @media (max-width: 980px) {{ .grid {{ grid-template-columns: 1fr; }} }}

          .card {{
            background: linear-gradient(180deg, var(--surface-2), var(--surface));
            border: 1px solid var(--line);
            border-radius: 16px;
            padding: 1rem;
            margin: .9rem 0;
            box-shadow: 0 8px 20px rgba(0,0,0,.18);
          }}

          label {{ display: block; font-weight: 600; margin-top: .45rem; }}
          input, textarea, select {{
            width: 100%;
            margin-top: .35rem;
            margin-bottom: .65rem;
            border-radius: 12px;
            border: 1px solid var(--line);
            background: #0d1430;
            color: var(--text);
            padding: .72rem .8rem;
          }}

          .btn {{
            background: linear-gradient(180deg, var(--primary), var(--primary-2));
            color: white;
            border: none;
            padding: .68rem 1rem;
            border-radius: 12px;
            cursor: pointer;
            font-weight: 600;
          }}

          .btn.secondary {{
            background: #222d50;
            border: 1px solid #3a4b7d;
          }}

          .btn.small {{ padding: .45rem .7rem; font-size: .9rem; }}

          .qrow {{
            border: 1px dashed #3f4f82;
            border-radius: 12px;
            padding: .75rem;
            margin: .6rem 0;
            background: rgba(6,12,28,.4);
          }}

          .meta {{ color: var(--muted); font-size: .93rem; }}
          .list-reset {{ margin: 0; padding-left: 1.2rem; }}
          .survey-item {{ margin: .5rem 0; line-height: 1.55; }}

          .chip {{
            display: inline-flex;
            padding: .18rem .55rem;
            border-radius: 999px;
            border: 1px solid var(--line);
            font-size: .8rem;
          }}

          .chip.ok {{ color: #9df5c2; border-color: rgba(23,201,100,.5); }}
          .chip.warn {{ color: #ffd7a1; border-color: rgba(245,165,36,.55); }}

          table {{ width: 100%; border-collapse: collapse; }}
          th, td {{ border: 1px solid #2d3a65; padding: .65rem; text-align: left; vertical-align: top; }}
          th {{ background: #16234a; }}

          .bars {{ margin-top: .4rem; }}
          .bar-track {{ width: 100%; background: #0b1330; border: 1px solid #273357; border-radius: 999px; height: 10px; }}
          .bar-fill {{ background: linear-gradient(90deg, #6c8cff, #7db8ff); height: 100%; border-radius: 999px; }}

          a {{ color: #8ca8ff; text-decoration: none; }}
          a:hover {{ text-decoration: underline; }}

          .row {{ display: flex; gap: .6rem; flex-wrap: wrap; }}
          .alert {{
            border: 1px solid rgba(245,165,36,.55);
            background: rgba(245,165,36,.08);
            color: #ffdfb2;
            padding: .7rem .8rem;
            border-radius: 10px;
            margin-bottom: .8rem;
          }}
        </style>
      </head>
      <body>
        {body}
      </body>
    </html>
    """


class SurveyHandler(BaseHTTPRequestHandler):
    def _send_html(self, html: str, status: int = 200) -> None:
        data = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _redirect(self, location: str) -> None:
        self.send_response(303)
        self.send_header("Location", location)
        self.end_headers()

    def _parse_form(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8")
        parsed = parse_qs(body)
        return {k: v[0] for k, v in parsed.items()}

    def _respondent_token(self, survey_id: int) -> str:
        ip = self.client_address[0] if self.client_address else "unknown"
        ua = self.headers.get("User-Agent", "unknown")
        seed = f"{survey_id}|{ip}|{ua}"
        return SurveyStorage.make_respondent_token(seed)

    @staticmethod
    def _question_input_row(position: int) -> str:
        return f"""
        <div class='qrow'>
          <label>Вопрос #{position}</label>
          <input name='question_text_{position}' placeholder='Например: Насколько вы довольны качеством сервиса?' />
          <label>Тип ответа</label>
          <select name='question_type_{position}'>
            <option value='text'>Свободный текст</option>
            <option value='rating'>Оценка 1-5</option>
            <option value='yes_no'>Да / Нет</option>
          </select>
        </div>
        """

    def do_GET(self):
        path = urlparse(self.path).path

        if path == "/":
            surveys = storage.list_surveys()
            surveys_count = len(surveys)
            active_count = sum(1 for row in surveys if row["is_active"])
            responses_count = sum(int(row["responses_count"] or 0) for row in surveys)

            survey_cards = "".join(
                f"<li class='survey-item'><b>{escape(row['title'])}</b> "
                f"<span class='meta'>— {escape(row['description'] or 'без описания')}</span><br/>"
                f"<span class='chip {'ok' if row['is_active'] else 'warn'}'>{'Активен' if row['is_active'] else 'Закрыт'}</span> "
                f"<span class='meta'>ответов: {row['responses_count']}</span> · "
                f"<a href='/survey/{row['id']}'>Пройти</a> · "
                f"<a href='/admin/results/{row['id']}'>Аналитика</a></li>"
                for row in surveys
            ) or "<li class='survey-item'>Пока опросов нет. Создайте первый справа.</li>"

            question_inputs = "".join(self._question_input_row(i) for i in range(1, 4))
            body = f"""
            <div class='hero'>
              <h1>Платформа онлайн-опросов и пользовательской обратной связи</h1>
              <p class='meta'>Профессиональный UI для дипломной демонстрации: создание анкет, сбор ответов, статусный контроль и аналитика.</p>
              <div class='row'>
                <span class='chip'>Опросов: {surveys_count}</span>
                <span class='chip'>Активных: {active_count}</span>
                <span class='chip'>Всего ответов: {responses_count}</span>
              </div>
            </div>

            <div class='grid'>
              <div class='card'>
                <h2>📋 Каталог опросов</h2>
                <ul class='list-reset'>{survey_cards}</ul>
              </div>

              <div class='card'>
                <h2>➕ Создать новый опрос</h2>
                <form method='post' action='/surveys' id='createForm'>
                  <label>Название</label>
                  <input name='title' placeholder='Оценка качества поддержки' required />

                  <label>Описание</label>
                  <textarea name='description' rows='3' placeholder='Цель опроса, аудитория, планируемое применение результатов'></textarea>

                  <div id='questionsBlock'>{question_inputs}</div>
                  <button class='btn small secondary' type='button' onclick='addQuestionRow()'>+ Добавить вопрос</button>
                  <button class='btn' type='submit'>Сохранить опрос</button>
                </form>
              </div>
            </div>

            <script>
              let qCounter = 3;
              function addQuestionRow() {{
                qCounter += 1;
                if (qCounter > 10) return;
                const block = document.getElementById('questionsBlock');
                const div = document.createElement('div');
                div.className = 'qrow';
                div.innerHTML = `
                  <label>Вопрос #${{qCounter}}</label>
                  <input name='question_text_${{qCounter}}' placeholder='Введите вопрос' />
                  <label>Тип ответа</label>
                  <select name='question_type_${{qCounter}}'>
                    <option value='text'>Свободный текст</option>
                    <option value='rating'>Оценка 1-5</option>
                    <option value='yes_no'>Да / Нет</option>
                  </select>
                `;
                block.appendChild(div);
              }}
            </script>
            """
            self._send_html(page("Система онлайн-опросов", body))
            return

        if path.startswith("/survey/"):
            try:
                survey_id = int(path.split("/")[-1])
            except ValueError:
                self._send_html(page("Ошибка", "<div class='alert'>Некорректный идентификатор.</div>"), status=400)
                return

            survey, questions = storage.get_survey(survey_id)
            if not survey:
                self._send_html(page("Не найдено", "<div class='alert'>Опрос не найден.</div>"), status=404)
                return
            if not survey["is_active"]:
                self._send_html(page("Опрос закрыт", "<div class='alert'>Сбор ответов по этому опросу завершен.</div><p><a href='/'>← На главную</a></p>"), status=403)
                return

            fields = []
            for q in questions:
                qid = int(q["id"])
                qtext = escape(q["text"])
                qtype = q["question_type"]
                if qtype == "rating":
                    control = (
                        f"<select name='q_{qid}' required>"
                        "<option value=''>Выберите оценку</option>"
                        "<option value='1'>1 — Очень плохо</option>"
                        "<option value='2'>2 — Плохо</option>"
                        "<option value='3'>3 — Нормально</option>"
                        "<option value='4'>4 — Хорошо</option>"
                        "<option value='5'>5 — Отлично</option></select>"
                    )
                elif qtype == "yes_no":
                    control = (
                        f"<select name='q_{qid}' required>"
                        "<option value=''>Выберите</option><option value='yes'>Да</option><option value='no'>Нет</option>"
                        "</select>"
                    )
                else:
                    control = f"<input name='q_{qid}' required placeholder='Введите ответ' />"
                fields.append(f"<label>{qtext}</label><div class='meta'>Тип: {qtype}</div>{control}")

            body = f"""
            <div class='hero'>
              <h1>{escape(survey['title'])}</h1>
              <p class='meta'>{escape(survey['description'])}</p>
            </div>
            <div class='card'>
              <form method='post' action='/survey/{survey_id}/submit'>
                {''.join(fields)}
                <button class='btn' type='submit'>Отправить ответы</button>
              </form>
            </div>
            <p><a href='/'>← На главную</a></p>
            """
            self._send_html(page(survey["title"], body))
            return

        if path.startswith("/admin/results/"):
            try:
                survey_id = int(path.split("/")[-1])
            except ValueError:
                self._send_html(page("Ошибка", "<div class='alert'>Некорректный идентификатор.</div>"), status=400)
                return

            survey, _ = storage.get_survey(survey_id)
            if not survey:
                self._send_html(page("Не найдено", "<div class='alert'>Опрос не найден.</div>"), status=404)
                return

            results = storage.aggregated_results(survey_id)
            total = storage.responses_count(survey_id)
            rows = []
            for r in results:
                answers_count = int(r["answers_count"] or 0)
                metric = [f"Ответов: {answers_count}"]

                if r["question_type"] == "rating" and r["avg_rating"] is not None:
                    avg_rating = float(r["avg_rating"])
                    percent = min(100, max(0, int(avg_rating / 5 * 100)))
                    metric.append(f"Средняя оценка: {avg_rating:.2f} / 5")
                    metric.append(
                        "<div class='bars'><div class='bar-track'><div class='bar-fill' style='width:"
                        f"{percent}%'></div></div></div>"
                    )

                if r["question_type"] == "yes_no":
                    yes_count = int(r["yes_count"] or 0)
                    no_count = int(r["no_count"] or 0)
                    total_yn = yes_count + no_count
                    yes_percent = int((yes_count / total_yn) * 100) if total_yn else 0
                    metric.append(f"Да: {yes_count}, Нет: {no_count}")
                    metric.append(
                        "<div class='bars'><div class='bar-track'><div class='bar-fill' style='width:"
                        f"{yes_percent}%'></div></div></div><div class='meta'>Доля «Да»: {yes_percent}%</div>"
                    )

                rows.append(
                    f"<tr><td>{escape(r['question_text'])}</td><td>{escape(r['question_type'])}</td><td>{''.join(metric)}</td></tr>"
                )

            status_text = "Активен" if survey["is_active"] else "Закрыт"
            status_cls = "ok" if survey["is_active"] else "warn"
            action = "close" if survey["is_active"] else "open"
            action_label = "Закрыть сбор" if survey["is_active"] else "Открыть сбор"

            body = f"""
            <div class='hero'>
              <h1>Аналитика: {escape(survey['title'])}</h1>
              <p class='meta'>{escape(survey['description'])}</p>
              <div class='row'>
                <span class='chip {status_cls}'>{status_text}</span>
                <span class='chip'>Уникальных респондентов: {total}</span>
              </div>
            </div>

            <div class='card'>
              <form method='post' action='/admin/surveys/{survey_id}/status'>
                <input type='hidden' name='action' value='{action}'/>
                <button class='btn secondary' type='submit'>{action_label}</button>
              </form>
            </div>

            <div class='card'>
              <h2>📊 Метрики по вопросам</h2>
              <table>
                <tr><th>Вопрос</th><th>Тип</th><th>Показатели</th></tr>
                {''.join(rows)}
              </table>
            </div>
            <p><a href='/'>← На главную</a></p>
            """
            self._send_html(page(f"Аналитика: {survey['title']}", body))
            return

        self._send_html(page("404", "<div class='alert'>Страница не найдена</div>"), status=HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/surveys":
            form = self._parse_form()
            title = form.get("title", "")
            description = form.get("description", "")

            questions = []
            for idx in range(1, 11):
                text = form.get(f"question_text_{idx}", "")
                qtype = form.get(f"question_type_{idx}", "text")
                if text.strip():
                    questions.append(QuestionInput(text=text, question_type=qtype))

            try:
                survey_id = storage.create_survey(title=title, description=description, questions=questions)
            except ValueError as err:
                self._send_html(page("Ошибка", f"<div class='alert'>{escape(str(err))}</div><p><a href='/'>← Назад</a></p>"), status=400)
                return

            self._redirect(f"/survey/{survey_id}")
            return

        if path.startswith("/survey/") and path.endswith("/submit"):
            chunks = path.strip("/").split("/")
            try:
                survey_id = int(chunks[1])
            except (IndexError, ValueError):
                self._send_html(page("Ошибка", "<div class='alert'>Некорректный идентификатор.</div>"), status=400)
                return

            survey, questions = storage.get_survey(survey_id)
            if not survey:
                self._send_html(page("Не найдено", "<div class='alert'>Опрос не найден.</div>"), status=404)
                return

            form = self._parse_form()
            answers = {int(q["id"]): form.get(f"q_{q['id']}", "") for q in questions}
            respondent_token = self._respondent_token(survey_id)
            try:
                storage.submit_answers(survey_id=survey_id, answers=answers, respondent_token=respondent_token)
            except ValueError as err:
                self._send_html(page("Ошибка валидации", f"<div class='alert'>{escape(str(err))}</div><p><a href='/survey/{survey_id}'>← Вернуться к опросу</a></p>"), status=400)
                return

            self._send_html(
                page(
                    "Спасибо!",
                    """
                    <div class='hero'>
                      <h1>Спасибо за обратную связь!</h1>
                      <p class='meta'>Ваш ответ сохранён и учтён в аналитике.</p>
                    </div>
                    <p><a href='/'>← Вернуться на главную</a></p>
                    """,
                )
            )
            return

        if path.startswith("/admin/surveys/") and path.endswith("/status"):
            chunks = path.strip("/").split("/")
            try:
                survey_id = int(chunks[2])
            except (IndexError, ValueError):
                self._send_html(page("Ошибка", "<div class='alert'>Некорректный идентификатор.</div>"), status=400)
                return

            action = self._parse_form().get("action", "")
            storage.set_survey_active(survey_id, is_active=(action == "open"))
            self._redirect(f"/admin/results/{survey_id}")
            return

        self._send_html(page("404", "<div class='alert'>Страница не найдена</div>"), status=HTTPStatus.NOT_FOUND)


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), SurveyHandler)
    print("Server started at http://127.0.0.1:8000")
    server.serve_forever()
