"""Local browser checks with mocked API responses; no live payments or calendar calls."""
import functools, http.server, json, pathlib, threading
from datetime import datetime, timedelta, timezone
from playwright.sync_api import sync_playwright
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(ROOT)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{server.server_port}/consultation/'
test_date=(datetime.now(timezone.utc)+timedelta(days=2)).date().isoformat()
api='https://6hy5v6405n5f1br8.dyb.lambda-web.us-east-2.on.aws'
try:
    with sync_playwright() as p:
        browser=p.chromium.launch(channel='chrome',headless=True)
        for width,height in [(1440,900),(390,844)]:
            page=browser.new_page(viewport={'width':width,'height':height})
            errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            def route(r):
                path=r.request.url.split(api)[-1]
                if path=='/v1/config': data={'availability':True,'checkout':True,'testAccessRequired':False,'mode':'live','durationMinutes':45,'amountMinor':12345,'currency':'usd','timeZone':'America/Chicago','name':'Configured consultation'}
                elif path.startswith('/v1/availability'): data={'slots':[{'start':test_date+'T15:00:00.000Z','end':test_date+'T16:00:00.000Z'}]}
                elif path=='/v1/bookings':
                    body=r.request.post_data_json
                    assert body['customer']['email']=='test@example.com'
                    assert len(body['key'])==64
                    assert 'x-booking-test-key' not in r.request.headers
                    data={'id':'a'*64,'state':'checkout','checkoutUrl':'https://checkout.stripe.com/test'}
                else: raise AssertionError(path)
                r.fulfill(status=200,content_type='application/json',body=json.dumps(data))
            page.route(api+'/**',route)
            page.route('https://checkout.stripe.com/**',lambda r:r.fulfill(body='Mock Stripe test checkout'))
            page.goto(url)
            page.wait_for_function("document.querySelector('[data-consultation-price]').textContent.includes('$123.45')")
            page.locator('#slot-form').wait_for(state='visible')
            page.locator('#booking-date').fill(test_date)
            page.get_by_role('button',name='Find available times').click()
            page.locator('#slot-options button').click()
            page.locator('#customer-name').fill('Test Customer')
            page.locator('#customer-email').fill('test@example.com')
            assert page.locator('#private-access').count()==0
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#checkout').click()
            page.wait_for_url('https://checkout.stripe.com/test')
            assert not errors,errors
            page.close()
        for width,height in [(1440,900),(768,1024),(390,844)]:
            home=browser.new_page(viewport={'width':width,'height':height})
            home.goto(url.replace('/consultation/','/'))
            home.wait_for_function("document.querySelector('[data-consultation-price]').textContent.includes('$100')")
            assert home.get_by_role('link',name='Book a Consultation',exact=True).count()==1
            assert home.locator('h1').inner_text()=="Shaving yaks so you don't have to."
            assert home.locator('nav a').all_text_contents()==['Services','About','Contact']
            assert home.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert home.locator('img').evaluate_all('(imgs)=>imgs.every(i=>i.complete && i.naturalWidth>0)')
            if width>950: assert 300<=home.locator('.hero').bounding_box()['height']<=350
            home.close()
        page=browser.new_page()
        page.route(api+'/**',lambda r:r.abort())
        page.goto(url)
        assert page.get_by_role('link',name='Send an inquiry').get_attribute('href')=='../contact/'
        assert page.locator('#slot-form').is_hidden()
        page.goto(url+'?booking='+'b'*64+'&result=success')
        page.wait_for_function("document.getElementById('booking-message').textContent.includes('redirect alone')")
        assert 'confirmed' not in page.locator('#booking-message').inner_text().replace('does not confirm','')
        for width in [1440,390]:
            page=browser.new_page(viewport={'width':width,'height':900})
            attempts=[]
            def contact_route(r):
                if r.request.url.endswith('/v1/contact/challenge'):
                    r.fulfill(status=200,content_type='application/json',body=json.dumps({'token':'mock-signed-token'}))
                elif r.request.url.endswith('/v1/config'):
                    r.fulfill(status=200,content_type='application/json',body=json.dumps({'business':'yakstack','service':'consulting','amountMinor':10000,'durationMinutes':60,'currency':'usd'}))
                elif r.request.url.endswith('/v1/contact'):
                    data=r.request.post_data_json;attempts.append(data)
                    assert data['company']=='Example company' and data['website']==''
                    r.fulfill(status=503 if len(attempts)==1 else 200,content_type='application/json',body=json.dumps({'error':'contact_delivery_unavailable'} if len(attempts)==1 else {'accepted':True}))
                else: raise AssertionError('Unexpected endpoint: '+r.request.url)
            page.route(api+'/**',contact_route)
            page.goto(url.replace('/consultation/','/contact/'))
            for field,value in {'name':'Sample Person','email':'visitor@example.com','company':'Example company','project':'We need help planning a migration to new infrastructure.'}.items(): page.locator('#'+field).fill(value)
            page.locator('#send-inquiry').click()
            page.locator('#retry-form').wait_for(state='visible')
            assert page.locator('#company').input_value()=='Example company'
            page.locator('#retry-form').click();page.locator('#send-inquiry').click()
            page.wait_for_function("document.getElementById('contact-status').textContent.includes('accepted your inquiry for delivery')")
            assert page.locator('#send-inquiry').is_disabled()
            assert page.locator('a[href^="mailto:"]').count()==0
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert '$100' in page.locator('#consultation-offer').inner_text()
            page.close()
        browser.close()
    print('PASS: desktop/mobile selection, test checkout redirect, offline contact link, and untrusted success redirect')
finally:
    server.shutdown()
