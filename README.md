# موجز التقنية

صفحة عربية ثابتة لآخر أخبار التكنولوجيا. كل خبر يظهر بعنوان، وملخص قصير، واسم المصدر، ووقت النشر، ورابط المقال الأصلي.

الأخبار تُحفظ في ملف `news.json`. الصفحة تقرأه مباشرة، بدون خطوة بناء وبدون خادم.

بعد تفعيل GitHub Pages مرة واحدة، العنوان العام هو:

**https://basemh1234-sudo.github.io/tech-news/**

المستودع لازم يكون **عامًا (Public)** حتى ينشر GitHub Pages الموقع مجانًا.

## بعد الدمج: اضغط هذه الخطوات مرة واحدة

### 1) اختر GitHub Actions كمصدر للنشر

1. افتح [المستودع](https://github.com/basemh1234-sudo/tech-news).
2. اضغط **Settings**.
3. من القائمة الجانبية اضغط **Pages**.
4. تحت **Build and deployment** غيّر **Source** إلى **GitHub Actions**.

الاختيار يُحفظ وحده. لا تختر **Deploy from a branch**.

### 2) اسمح لـ Actions بالكتابة حتى يُحفظ ملف الأخبار

1. من **Settings** اضغط **Actions** ثم **General**.
2. في قسم **Workflow permissions** اختر **Read and write permissions**.
3. اضغط **Save**.

بدون هذا الاختيار، التحديث المجدول لا يقدر يحفظ `news.json` داخل المستودع.

### 3) شغّل التحديث مرة واحدة حتى تظهر الصفحة فورًا

1. اضغط تبويب **Actions**.
2. إذا ظهرت رسالة تطلب تشغيل الإجراءات لأول مرة، اضغط زر التفعيل.
3. من القائمة اليسرى اختر **Update news**.
4. اضغط **Run workflow**.
5. خلّ الفرع **main**، ثم اضغط **Run workflow** الأخضر داخل القائمة.

بعد دقيقة أو دقيقتين افتح:

https://basemh1234-sudo.github.io/tech-news/

إذا فشل أول نشر لأن Pages ما كان مفعّلًا، كرر الخطوة 3 بعد ضبط الإعدادات. أو من **Actions** اختر **Deploy GitHub Pages** ثم **Run workflow**.

إذا فشل الحفظ بسبب حماية فرع `main`، اسمح لـ GitHub Actions بالدفع إلى `main`. المهمة تكتب `news.json` مباشرة على هذا الفرع.

## من أين تأتي الأخبار؟

تم التأكد أن هذه الخلاصات ترد بمحتوى RSS أو Atom حقيقي:

- The Verge — `https://www.theverge.com/rss/index.xml`
- TechCrunch — `https://techcrunch.com/feed/`
- Ars Technica — `https://feeds.arstechnica.com/arstechnica/index`
- WIRED — `https://www.wired.com/feed/rss`
- البوابة التقنية (AIT News) — `https://www.aitnews.com/feed/`
- أراجيك — `https://www.arageek.com/feed/`
- عرب هاردوير — `https://arabhardware.net/feed`

رابط قسم التقنية عند أراجيك (`/tech/feed/`) يرجع 404. الخلاصة العامة تعمل، والسكربت يبقي أخبار التقنية فقط: التصنيف «تك و AI» أو الروابط التي فيها `/tech/`.

موقع عالم التقنية (`tech-wd.com`) وموقع التقنية بلا حدود (`unlimit-tech.com`) رجعا صفحة حماية 403، لذلك ما انضافا.

## التحديث التلقائي

- `.github/workflows/update-news.yml` يجلب الخلاصات كل 3 ساعات، ويمكن تشغيله يدويًا من **Actions**. إذا تغيّرت العناوين يحفظ `news.json` ثم ينشر الصفحة.
- `.github/workflows/pages.yml` ينشر الصفحة عند كل دفع إلى فرع `main`.

جيتهاب أحيانًا يؤخر التشغيل المجدول عدة دقائق. هذا طبيعي.

## تشغيل محلي

```bash
python3 scripts/fetch_news.py
python3 -m http.server 8000
```

ثم افتح http://127.0.0.1:8000

السكربت يستخدم مكتبة بايثون القياسية فقط. لا توجد خطوة بناء للصفحة.

الخط هو IBM Plex Sans Arabic ومرخّص برخصة SIL Open Font License. نص الرخصة في `fonts/OFL.txt`.
