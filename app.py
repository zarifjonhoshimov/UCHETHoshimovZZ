from html import escape
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from storage import SurveyStorage

storage = SurveyStorage()


def page(title: str, body: str) -> str:
    return f"""
    <html lang='ru'>
      <head>
        <meta charset='utf-8'/>
        <title>{escape(title)}</title>
        <style>
          body {{ font-family: Arial, sans-serif; max-width: 900px; margin: 2rem auto; }}
          textarea, input {{ width: 100%; margin: .4rem 0; padding: .5rem; }}
          .card {{ border: 1px solid #ddd; border-radius: 8px; padding: 1rem; margin: 1rem 0; }}
          .btn {{ background: #0057d9; color: white; border: none; padding: .6rem 1rem; border-radius: 6px; cursor: pointer; }}
          a {{ text-decoration: none; color: #0057d9; }}
        </style>
      </head>
      <body>
        <h1>{escape(title)}</h1>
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

    def _parse_form(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8")
        parsed = parse_qs(body)
        return {k: v[0] for k, v in parsed.items()}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            surveys = storage.list_surveys()
            survey_cards = "".join(
                f"<li><b>{escape(row['title'])}</b> — "
                f"<a href='/survey/{row['id']}'>Пройти</a> | "
                f"<a href='/admin/results/{row['id']}'>Результаты</a></li>"
                for row in surveys
            ) or "<li>Пока опросов нет.</li>"

            body = f"""
            <div class='card'>
              <h2>Создать опрос</h2>
              <form method='post' action='/surveys'>
                <label>Название опроса</label>
                <input name='title' placeholder='Оценка качества сервиса' required />
                <label>Вопросы (каждый с новой строки)</label>
                <textarea name='questions' rows='6' required></textarea>
                <button class='btn' type='submit'>Создать</button>
              </form>
            </div>
            <div class='card'>
              <h2>Доступные опросы</h2>
              <ul>{survey_cards}</ul>
            </div>
            """
            self._send_html(page("Система онлайн-опросов", body))
            return

        if path.startswith("/survey/"):
            try:
                survey_id = int(path.split("/")[-1])
            except ValueError:
                self._send_html(page("Ошибка", "Некорректный идентификатор."), status=400)
                return
            survey, questions = storage.get_survey(survey_id)
            if not survey:
                self._send_html(page("Не найдено", "Опрос не найден."), status=404)
                return

            fields = "".join(
                f"<label>{escape(q['text'])}</label><input name='q_{q['id']}' required />"
                for q in questions
            )
            body = f"""
            <div class='card'>
              <form method='post' action='/survey/{survey_id}/submit'>
                {fields}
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
                self._send_html(page("Ошибка", "Некорректный идентификатор."), status=400)
                return
            survey, _ = storage.get_survey(survey_id)
            if not survey:
                self._send_html(page("Не найдено", "Опрос не найден."), status=404)
                return

            results = storage.aggregated_results(survey_id)
            rows = "".join(
                f"<tr><td>{escape(r['question_text'])}</td><td>{r['answers_count']}</td></tr>"
                for r in results
            )
            body = f"""
            <div class='card'>
              <table border='1' cellpadding='6' cellspacing='0'>
                <tr><th>Вопрос</th><th>Количество ответов</th></tr>
                {rows}
              </table>
            </div>
            <p><a href='/'>← На главную</a></p>
            """
            self._send_html(page(f"Результаты: {survey['title']}", body))
            return

        self._send_html(page("404", "Страница не найдена"), status=HTTPStatus.NOT_FOUND)

    def do_POST(self):
        path = urlparse(self.path).path

        if path == "/surveys":
            form = self._parse_form()
            title = form.get("title", "")
            questions = form.get("questions", "").splitlines()
            try:
                survey_id = storage.create_survey(title, questions)
            except ValueError as err:
                self._send_html(page("Ошибка", escape(str(err))), status=400)
                return

            self.send_response(303)
            self.send_header("Location", f"/survey/{survey_id}")
            self.end_headers()
            return

        if path.startswith("/survey/") and path.endswith("/submit"):
            chunks = path.strip("/").split("/")
            try:
                survey_id = int(chunks[1])
            except (IndexError, ValueError):
                self._send_html(page("Ошибка", "Некорректный идентификатор."), status=400)
                return
            survey, questions = storage.get_survey(survey_id)
            if not survey:
                self._send_html(page("Не найдено", "Опрос не найден."), status=404)
                return

            form = self._parse_form()
            answers = {}
            for q in questions:
                key = f"q_{q['id']}"
                answers[int(q["id"])] = form.get(key, "")
            storage.submit_answers(survey_id, answers)

            self._send_html(
                page(
                    "Спасибо!",
                    "<p>Ваши ответы сохранены.</p><p><a href='/'>Вернуться на главную</a></p>",
                )
            )
            return

        self._send_html(page("404", "Страница не найдена"), status=HTTPStatus.NOT_FOUND)


if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), SurveyHandler)
    print("Server started at http://127.0.0.1:8000")
    server.serve_forever()
