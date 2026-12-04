import requests

TOKEN = "EAAZC3aNFNCrABTK7Vkm0ptzuV8eKZAQKGggEL7FgduZA7uUZAuRGCsLYU7VtVP2apBy2G6DB27A9ySXZCPa61jTVr1CVU9nEhxGaMZCV2QSkDjUMxx7LvTZBbZAL2e3ok5I7R2qrurxjkAQaNSmIqZAFvkEQkfEjjBwTfRrVNx6sOjdhqws2GMHPHlYZBsxTWLqjrlZCQZDZD"
PHONE_NUMBER_ID = "1475431525650473"
TO = "923176396575"

url = f"https://graph.facebook.com/v21.0/{PHONE_NUMBER_ID}/messages"
headers = {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
data = {
    "messaging_product": "whatsapp",
    "to": TO,
    "type": "template",
    "template": {"name": "hello_world", "language": {"code": "en_US"}},
}

res = requests.post(url, headers=headers, json=data)
print(res.status_code, res.text)