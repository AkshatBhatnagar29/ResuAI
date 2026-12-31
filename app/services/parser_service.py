import base64
import re

from bs4 import BeautifulSoup


class EmailParser:

    @staticmethod
    def get_headers(payload):

        headers = {}

        for header in payload.get("headers", []):

            headers[header["name"]] = header["value"]

        return headers

    @staticmethod
    def _find_part(payload, mime_type):
        """Depth-first search, since attachments nest the text parts."""

        if payload.get("mimeType") == mime_type and not payload.get("filename"):

            data = payload.get("body", {}).get("data")

            if data:
                return base64.urlsafe_b64decode(
                    data + "=" * (-len(data) % 4)
                ).decode("utf-8", errors="replace")

        for part in payload.get("parts", []):

            found = EmailParser._find_part(part, mime_type)

            if found:
                return found

        return ""

    @staticmethod
    def get_body(payload):

        text = EmailParser._find_part(payload, "text/plain")

        if text.strip():
            return text

        html = EmailParser._find_part(payload, "text/html")

        if not html:
            return ""

        soup = BeautifulSoup(html, "html.parser")

        for tag in soup(["script", "style"]):
            tag.decompose()

        # Keep link targets: the RecruitSage URL is often behind a button.
        for a in soup.find_all("a", href=True):
            a.append(f" {a['href']} ")

        return soup.get_text(separator="\n", strip=True)

    @staticmethod
    def extract_links(text):

        links = re.findall(r'https?://[^\s<>"\']+', text)

        return [link.rstrip(".,;:!?)]}*") for link in links]
