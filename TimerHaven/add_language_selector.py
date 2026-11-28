import os
import re

# Your translation dropdown (put your actual dropdown here)
language_selector = '''
<div class="language-select">
  <label for="lang-select"><strong id="language-label">Language:</strong></label>
  <select id="lang-select">
    <option value="en">English</option>
    <option value="fr">Français</option>
    <option value="es">Español</option>
    <option value="de">Deutsch</option>
    <option value="ru">Русский</option>
    <option value="el">Ελληνικά</option>
    <option value="ar">العربية</option>
  </select>
</div>
'''

# Your translation JavaScript (put your actual JS code here)
translation_script = '''
<script>
// Translation dictionary and updateLanguage function here
// Paste your original translation JS code from your working homepage
</script>
'''

def process_html_file(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        html = f.read()

    # Insert the language selector right after <body>
    html = re.sub(r'(<body[^>]*>)', r'\1\n' + language_selector, html, count=1)

    # Insert the translation script before </body>
    if translation_script.strip() not in html:
        html = html.replace('</body>', translation_script + '\n</body>')

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Updated: {filepath}")

def main():
    # Change this to your site directory (relative to where you run the script)
    site_dir = "en"
    for filename in os.listdir(site_dir):
        if filename.endswith(".html"):
            process_html_file(os.path.join(site_dir, filename))

if __name__ == "__main__":
    main()