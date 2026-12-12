import base64
from datetime import datetime
import io
import json
import os
import urllib.parse
import urllib.request
from deep_translator import GoogleTranslator
from flask import Flask, Response, jsonify, render_template, request
from gtts import gTTS
from jinja2 import TemplateNotFound
from PIL import Image, ImageOps
import pytesseract

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024


@app.after_request
def add_security_headers(response):
  response.headers['X-Content-Type-Options'] = 'nosniff'
  response.headers['X-Frame-Options'] = 'SAMEORIGIN'
  response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'

  # ہر HTML صفحے میں خودکار Google Verification Tag شامل کرنے کا کوڈ
  if response.content_type and 'text/html' in response.content_type:
    html = response.get_data(as_text=True)
    meta_tag = (
        '<meta name="google-site-verification"'
        ' content="sOrFz091ti0M-5BGyIdGULqPBVxiEK_Wiebfa4WxQpM" />'
    )
    if meta_tag not in html and '<head>' in html:
      html = html.replace('<head>', f'<head>\n  {meta_tag}', 1)
      response.set_data(html)
  return response


@app.route('/')
def home():
  return render_template('index.html')


@app.route('/calculator')
def calculator():
  return render_template('calculator.html')


@app.route('/scanner')
def scanner():
  return render_template('scanner.html')


@app.route('/dictionary')
def dictionary():
  return render_template('dictionary.html')


@app.route('/translator')
def translator():
  return render_template('translator.html')


@app.route('/about')
def about():
  return render_template('about.html')


@app.route('/contact')
def contact():
  return render_template('contact.html')


@app.route('/privacy')
def privacy():
  return render_template('privacy.html')


@app.route('/login')
def login():
  return render_template('login.html')


@app.route('/signup')
def signup():
  return render_template('signup.html')


@app.route('/profile')
def profile():
  return render_template('profile.html')


@app.route('/robots.txt')
def robots():
  base_url = request.url_root.rstrip('/')
  lines = [
      'User-agent: *',
      'Allow: /',
      'Disallow: /api/',
      'Disallow: /login',
      'Disallow: /signup',
      'Disallow: /profile',
      f'Sitemap: {base_url}/sitemap.xml',
  ]
  return Response('\n'.join(lines), mimetype='text/plain')


@app.route('/sitemap.xml')
def sitemap():
  base_url = request.url_root.rstrip('/')
  today = datetime.now().strftime('%Y-%m-%d')
  public_pages = [
      ('/', '1.0', 'daily'),
      ('/calculator', '0.9', 'weekly'),
      ('/translator', '0.9', 'weekly'),
      ('/scanner', '0.9', 'weekly'),
      ('/dictionary', '0.8', 'weekly'),
      ('/about', '0.6', 'monthly'),
      ('/contact', '0.6', 'monthly'),
      ('/privacy', '0.5', 'monthly'),
  ]
  schema_url = 'http://www.sitemaps.org' + '/schemas/sitemap/0.9'
  xml = [
      '<?xml version="1.0" encoding="UTF-8"?>',
      f'<urlset xmlns="{schema_url}">',
  ]
  for path, priority, freq in public_pages:
    xml.append('  <url>')
    xml.append(f'    <loc>{base_url}{path}</loc>')
    xml.append(f'    <lastmod>{today}</lastmod>')
    xml.append(f'    <changefreq>{freq}</changefreq>')
    xml.append(f'    <priority>{priority}</priority>')
    xml.append('  </url>')
  xml.append('</urlset>')
  return Response('\n'.join(xml), mimetype='application/xml')


@app.route('/<filename>.html')
def google_verify_file(filename):
  if filename.startswith('google'):
    return app.send_static_file(f'{filename}.html')
  return 'Not Found', 404


def generate_voice_base64(text, lang_code):
  try:
    clean_lang = (
        lang_code
        if lang_code in ['zh-CN', 'zh-TW']
        else lang_code.split('-')[0]
    )
    tts = gTTS(text=text, lang=clean_lang, slow=False)
    fp = io.BytesIO()
    tts.write_to_fp(fp)
    fp.seek(0)
    return base64.b64encode(fp.read()).decode('utf-8')
  except Exception:
    return ''


@app.route('/api/v2/translate', methods=['POST'])
def api_v2_translate():
  try:
    data = request.get_json(silent=True) or {}
    text = data.get('text', '').strip()
    source = data.get('source', 'auto')
    target = data.get('target', 'en')

    if not text:
      return (
          jsonify(
              {'status': 'error', 'message': 'براہ کرم کچھ لکھیں یا بولیں۔'}
          ),
          400,
      )

    translated = GoogleTranslator(source=source, target=target).translate(text)
    audio_b64 = generate_voice_base64(translated, target)

    return jsonify({
        'status': 'success',
        'translated_text': translated,
        'audio_base64': audio_b64,
    })
  except Exception:
    return (
        jsonify({
            'status': 'error',
            'message': 'انٹرنیٹ یا سرور کا مسئلہ ہے، دوبارہ کوشش کریں۔',
        }),
        500,
    )


@app.route('/api/v2/ocr', methods=['POST'])
def api_v2_ocr():
  try:
    if 'image' not in request.files:
      return (
          jsonify(
              {'status': 'error', 'message': 'کوئی تصویر منتخب نہیں کی گئی۔'}
          ),
          400,
      )

    file = request.files['image']
    target = request.form.get('target', 'ur')

    img = ImageOps.exif_transpose(Image.open(file.stream))
    extracted = pytesseract.image_to_string(img).strip()

    if not extracted:
      return (
          jsonify({
              'status': 'error',
              'message': 'تصویر میں کوئی واضح تحریر نہیں ملی۔',
          }),
          400,
      )

    translated = GoogleTranslator(source='auto', target=target).translate(
        extracted
    )
    audio_b64 = generate_voice_base64(translated, target)

    return jsonify({
        'status': 'success',
        'extracted_text': extracted,
        'translated_text': translated,
        'audio_base64': audio_b64,
    })
  except Exception:
    return (
        jsonify({
            'status': 'error',
            'message': 'تصویر پڑھنے یا ترجمہ کرنے میں مسئلہ ہوا۔',
        }),
        500,
    )


@app.route('/api/v2/dictionary', methods=['POST'])
def api_v2_dictionary():
  try:
    data = request.get_json(silent=True) or {}
    word = data.get('word', '').strip()
    target_lang = data.get('target', 'ur')

    if not word:
      return (
          jsonify({'status': 'error', 'message': 'براہ کرم کوئی لفظ لکھیں۔'}),
          400,
      )

    meaning = GoogleTranslator(source='auto', target=target_lang).translate(word)
    en_word = GoogleTranslator(source='auto', target='en').translate(word)
    audio_b64 = generate_voice_base64(en_word, 'en')

    definition = ''
    example = ''
    part_of_speech = ''
    try:
      base_api = 'https://api.dictionaryapi.dev' + '/api/v2/entries/en/'

      api_url = base_api + urllib.parse.quote(en_word.lower())
      req = urllib.request.urlopen(api_url, timeout=5)
      dict_data = json.loads(req.read().decode('utf-8'))
      meanings = dict_data[0].get('meanings', [])
      if meanings:
        part_of_speech = meanings[0].get('partOfSpeech', '')
        defs = meanings[0].get('definitions', [])
        if defs:
          definition = defs[0].get('definition', '')
          example = defs[0].get('example', '')
    except Exception:
      pass

    return jsonify({
        'status': 'success',
        'word': word,
        'meaning': meaning,
        'part_of_speech': part_of_speech,
        'definition': definition,
        'example': example,
        'audio_base64': audio_b64,
    })
  except Exception:
    return (
        jsonify(
            {'status': 'error', 'message': 'لفظ تلاش کرنے میں مسئلہ ہوا۔'}
        ),
        500,
    )


@app.errorhandler(404)
def page_not_found(e):
  return (
      '<div style="font-family:sans-serif;text-align:center;padding:50px;">'
      '<h1>404 - صفحہ نہیں ملا</h1>'
      '<p>مطلوبہ صفحہ موجود نہیں ہے۔</p>'
      '<a href="/" style="color:#2563eb;font-weight:bold;">ہوم پیج پر واپس'
      ' جائیں</a>'
      '</div>',
      404,
  )


@app.errorhandler(TemplateNotFound)
def missing_template(e):
  return (
      '<div style="font-family:sans-serif;text-align:center;padding:50px;">'
      '<h1>صفحہ زیرِ تعمیر ہے</h1>'
      '<p>یہ صفحہ جلد دستیاب ہوگا۔</p>'
      '<a href="/" style="color:#2563eb;font-weight:bold;">ہوم پیج پر واپس'
      ' جائیں</a>'
      '</div>',
      500,
  )


if __name__ == '__main__':
  is_debug = os.environ.get('FLASK_DEBUG', 'false').lower() == 'true'
  port = int(os.environ.get('PORT', 5000))
  app.run(host='0.0.0.0', port=port, debug=is_debug)
