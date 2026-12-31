"""Comment keyword -> private DM bot.

Someone writes RETSEPT under an ani_cook_ reel  -> gets the recipe in Direct.
Someone writes IRIM under a bizning_mahalla_ reel -> gets the irim's meaning in Direct.
Each comment is answered once (ids kept in posted/replied.txt).
"""
import os
import sys
from pathlib import Path

import requests

from post import GRAPH, ROOT, load_dotenv

STATE = ROOT / "posted" / "replied.txt"

KEYWORDS = {
    "ANICOOK": ("retsept", "recipe", "рецепт", "resept"),
    "MAHALLA": ("irim", "ирим"),
}

PUBLIC_REPLY = {
    "ANICOOK": "Direktingizga yubordik 📩 Yoqimli ishtaha! 🐧",
    "MAHALLA": "Direktingizga yubordik 📩 😉",
}

FOOTER = {
    "ANICOOK": "\n\nYana retseptlar uchun obuna bo'ling: @ani_cook_ 🐧👩‍🍳",
    "MAHALLA": "\n\nYangi irimlar har kuni 17:00 da: @bizning_mahalla_ 😄",
}

# Caption word -> message. First match wins.
RECIPES = [
    ("dolchin", """🍥 DOLCHINLI BULOCHKA (12 dona)

Kerak:
• 500 g un, 250 ml iliq sut, 1 ta tuxum
• 10 g quruq xamirturush, 60 g shakar, 80 g sariyog', tuz
• Ichiga: 100 g yumshoq sariyog', 120 g jigarrang shakar, 2 osh qoshiq dolchin
• Krem: 100 g qaymoqli pishloq, 50 g shakar kukuni, 1 osh qoshiq sut

Tayyorlash:
1. Sut, xamirturush va shakarni aralashtirib 10 daqiqa qoldiring.
2. Un, tuxum, tuz, eritilgan sariyog' qo'shib yumshoq xamir qoring. 1 soat iliq joyda oshiring.
3. Xamirni to'rtburchak qilib yoying, sariyog' surting, shakar va dolchin seping.
4. Rulet qilib o'rang, 12 bo'lakka kesib qolipga tering, yana 30 daqiqa oshiring.
5. 180°C da 20–25 daqiqa pishiring.
6. Issiqligida ustidan krem surting! 😍"""),
    ("koreyscha", """🍗 KOREYSCHA QOVURILGAN TOVUQ (4 kishilik)

Kerak:
• 1 kg tovuq qanoti yoki soni
• 1 ch.q. tuz, qalampir, 1 ch.q. maydalangan sarimsoq va zanjabil
• 100 g kraxmal + 50 g un, 150 ml muzdek suv
• Sous: 3 osh qoshiq ketchup, 2 osh qoshiq soya sousi, 3 osh qoshiq asal, 1 osh qoshiq achchiq qalampir pastasi (yoki chili), 3 bo'lak sarimsoq
• Kunjut va ko'k piyoz

Tayyorlash:
1. Tovuqni tuz, qalampir, sarimsoq, zanjabil bilan 20 daqiqa marinadlang.
2. Kraxmal, un va muzdek suvdan suyuq xamir qiling, tovuqni botiring.
3. 170°C yog'da 8–10 daqiqa qovuring, chiqarib 5 daqiqa dam bering.
4. Siri shu: 190°C da yana 2–3 daqiqa qovuring — shishadek qarsillaydi!
5. Sous mahsulotlarini tovada 2 daqiqa qaynating, tovuqni aralashtiring.
6. Ustiga kunjut va ko'k piyoz seping 🔥"""),
    ("makaron", """🧀 PISHLOQLI MAKARON (4 kishilik)

Kerak:
• 300 g makaron (shoxcha yoki naycha)
• 40 g sariyog', 2 osh qoshiq un, 500 ml sut
• 250 g qattiq pishloq (cheddar yoki rossiyskiy), 100 g mozzarella
• Tuz, qalampir, bir chimdim muskat yong'og'i

Tayyorlash:
1. Makaronni tuzli suvda deyarli pishguncha qaynatib, suzib oling.
2. Kastryulkada sariyog'ni eritib, unni qo'shib 1 daqiqa qovuring.
3. Sutni asta quyib, to'xtovsiz aralashtiring — quyuq sous bo'ladi.
4. Olovdan olib, pishloqni qo'shing, eriguncha aralashtiring. Tuz, qalampir, muskat.
5. Makaronni sousga soling, qolipga o'tkazing, ustiga mozzarella seping.
6. 200°C da 10 daqiqa, usti qizarguncha pishiring. Cho'zilib ketadi! 🤤"""),
    ("shaurma", """🌯 TOVUQ SHAURMA (4 dona)

Kerak:
• 600 g tovuq filesi yoki soni
• Marinad: 3 osh qoshiq qatiq, 1 osh qoshiq limon sharbati, 2 bo'lak sarimsoq, 1 ch.q. zira, 1 ch.q. paprika, ½ ch.q. zarchava, tuz, qalampir
• 4 ta yupqa lavash
• Bodring, pomidor, karam, piyoz
• Sous: 4 osh qoshiq qatiq + 2 osh qoshiq mayonez + 1 bo'lak sarimsoq + ukrop

Tayyorlash:
1. Tovuqni marinadda kamida 1 soat (yaxshisi bir kecha) saqlang.
2. Qizigan tovada har tomonini 5–6 daqiqadan qizartirib qovuring, yupqa to'g'rang.
3. Sous mahsulotlarini aralashtiring.
4. Lavashga sous surting, go'sht va sabzavotlarni tering.
5. Mahkam o'rab, quruq tovada ikki tomonini 1 daqiqadan qizdiring.
6. Ko'chadagidan ham mazali! 😉"""),
    ("birria", """🌮 BIRRIA TAKOS (4 kishilik)

Kerak:
• 1 kg mol go'shti (son yoki qovurg'a)
• 3 ta quruq chili qalampir (yoki 2 qoshiq qizil qalampir kukuni)
• 2 ta pomidor, 1 ta piyoz, 5 bo'lak sarimsoq
• 1 ch.q. zira, 1 ch.q. kashnich urug'i, dafna bargi, tuz
• 12 ta makkajo'xori lavashi (tortilla), 200 g pishloq
• Ko'k piyoz va kashnich ko'kati

Tayyorlash:
1. Qalampir, pomidor, piyoz, sarimsoq va ziravorlarni 1 stakan qaynoq suv bilan blenderda maydalang.
2. Go'shtni tuzlab, qozonda har tomonini qizartiring.
3. Sousni quying, 1 litr suv qo'shing, qopqog'ini yopib 3 soat past olovda dimlang.
4. Go'shtni olib, sanchqi bilan tolalab ajrating. Sho'rva (konsome) qoladi.
5. Lavashni sho'rvaning yog'iga botiring, tovaga qo'ying, ustiga pishloq va go'sht soling, buklab ikki tomonini qizartiring.
6. Issiq sho'rvaga botirib yeng! 🔥"""),
    ("souffl", """🥞 YAPONCHA SUFLE QUYMOQ (2 kishilik)

Kerak:
• 2 ta tuxum (oqi va sarig'i alohida)
• 2 osh qoshiq sut
• 3 osh qoshiq un, ½ ch.q. qabartma kukun
• 2 osh qoshiq shakar, bir chimdim tuz, vanil
• Sariyog', asal yoki qaymoq

Tayyorlash:
1. Sariqni sut, un, qabartma kukun va vanil bilan aralashtiring.
2. Oqini muzdek holda mikserda ko'pirtiring, shakarni asta qo'shib, qattiq cho'qqi hosil bo'lguncha uring.
3. Oqini 3 marta bo'lib sariqli aralashmaga ehtiyotkorlik bilan qo'shing (ko'pigi tushmasin).
4. Tovani eng past olovda yog'lang, qoshiq bilan baland qilib soling, 2 qoshiq suv tomizib qopqog'ini yoping.
5. 5 daqiqadan so'ng ag'daring, yana 5 daqiqa pishiring.
6. Ustiga sariyog' va asal qo'yib, darhol torting ☁️"""),
    ("tiramisu", """☕ TIRAMISU (6 kishilik)

Kerak:
• 500 g maskarpone (yoki yog'li qaymoq-pishloq)
• 3 ta tuxum, 100 g shakar
• 200 g savoyardi pechenyesi
• 300 ml kuchli qahva (sovutilgan)
• Kakao kukuni

Tayyorlash:
1. Sariqni shakar bilan oqarib ketguncha ko'pirtiring, maskarponeni qo'shib aralashtiring.
2. Oqini alohida qattiq ko'pirtirib, kremga asta qo'shing.
3. Pechenyeni qahvaga 1 soniya botirib, idish tagiga terib chiqing.
4. Ustiga kremning yarmini suring, yana pechenye, yana krem.
5. Muzlatkichda kamida 6 soat (yaxshisi bir kecha) turg'izing.
6. Berishdan oldin ustiga kakao seping ✨"""),
    ("kebab", """🍢 KO'MIRDA QO'Y GO'SHTI KABOB (4 kishilik)

Kerak:
• 1 kg qo'y go'shti (son qismi) + 150 g dumba
• 3 ta katta piyoz
• 1 ch.q. zira, 1 ch.q. qora murch, tuz
• 1 ch.q. maydalangan kashnich urug'i

Tayyorlash:
1. Go'shtni 3–4 sm bo'laklarga to'g'rang, dumbani kichikroq qilib kesing.
2. Piyozni halqa qilib to'g'rang, qo'lda siqib sharbatini chiqaring.
3. Go'sht, piyoz, ziravor va tuzni aralashtirib, 3–4 soat (yoki bir kecha) muzlatkichda marinadlang.
4. Sixga go'sht–dumba–go'sht tartibida tering.
5. Cho'g'i qizargan, alangasiz ko'mirda 10–12 daqiqa, tez-tez aylantirib pishiring.
6. Piyoz-sirka salati va issiq non bilan torting 🔥"""),
    ("biryani", """🍛 TOVUQLI BIRYANI (5 kishilik)

Kerak:
• 1 kg tovuq, 500 g basmati guruch
• 250 g qatiq, 3 ta piyoz, 2 ta pomidor
• 1 osh q. zanjabil-sarimsoq pastasi
• Ziravorlar: zira, dolchin, qalampirmunchoq, kardamon, dafna, zarchava, garam masala
• Yalpiz, kashnich, 50 g sariyog', bir chimdim za'faron + 3 osh q. iliq sut

Tayyorlash:
1. Tovuqni qatiq, zanjabil-sarimsoq, zarchava, garam masala va tuz bilan 1 soat marinadlang.
2. Piyozni ingichka to'g'rab, oltin rangga kelguncha qovuring.
3. Guruchni butun ziravorlar bilan sho'r suvda 70% pishguncha qaynatib, suzib oling.
4. Qozonga tovuq va pomidor soling, 15 daqiqa dimlang.
5. Ustiga guruch, qovurilgan piyoz, yalpiz, kashnich, sariyog' va za'faronli sut qo'ying.
6. Qopqog'ini zich yopib, 25 daqiqa eng past olovda dimlang. Aralashtirmasdan torting ✨"""),
]

IRIMS = [
    ("supur", """🧹 "KECHASI UYNI SUPURMA" irimining siri

Qadimda uylar shamchiroq yoki moychiroq bilan yoritilgan. Qorong'ida supurilsa, yerga tushib qolgan uzuk, tanga yoki zarur narsalar ham supurgi bilan tashqariga chiqib ketardi. Shundan "kechasi supursang, davlat chiqib ketadi" deyishgan.

Ya'ni buvilarimiz aslida: "Qorong'ida qimmatli narsangni yo'qotib qo'yma" demoqchi bo'lishgan 😉"""),
    ("tirnoq", """✂️ "KECHASI TIRNOQ OLMA" irimining siri

Elektr yo'q paytlarda kechasi tirnoq olish xavfli edi: qorong'ida pichoq yoki qaychi bilan barmoqni kesib olish oson bo'lgan. Kesilgan tirnoqlar esa yerga sochilib, ovqatga yoki to'shakka tushardi.

Shuning uchun "rizqing kamayadi" deb qo'rqitishgan. Asl ma'nosi: "Yorug'da, ehtiyot bo'lib ol!" 😄"""),
    ("ostona", """🚪 "OSTONADA TURIB SO'RASHMA" irimining siri

Ostonada turib gaplashish mehmonni ichkariga taklif qilmaslik, hurmatsizlik belgisi hisoblangan. Qishda esa eshik ochiq turib, uyning issig'i chiqib ketardi va hamma sovuq qotardi.

Ya'ni asl ma'nosi: "Mehmonni ichkariga chaqir, eshikni ochiq qoldirma!" 😅"""),
    ("hushtak", """🎶 "KECHASI HUSHTAK CHALMA" irimining siri

Kechasi jimjitlikda hushtak ovozi juda uzoqqa eshitiladi. Qadimda bu qo'shnilarni, uxlab yotgan bolalarni uyg'otar, it va mollarni bezovta qilardi. Bundan tashqari, hushtak o'g'rilar bir-biriga belgi berish usuli ham bo'lgan.

Shuning uchun "balo keladi" deyishgan. Asl ma'nosi: "Kechasi tinchlikni buzma!" 😳"""),
    ("qarg", """🐦‍⬛ "QARG'A QAQILLASA, MEHMON KELADI" irimining siri

Qarg'a juda ziyrak qush. Qishloqda daraxt tepasida o'tirib, yo'lda notanish odam yoki arava yaqinlashsa, birinchi bo'lib qaqillab xabar beradi. Shuning uchun qarg'a qaqillashi bilan ko'pincha rostdan ham mehmon kirib kelardi!

Buvilarimiz buni yaxshilikka yo'yishgan: "Dasturxoningni tayyorla, choynakni qo'y — mehmon atoyi Xudo, u o'zi bilan baraka olib keladi" 🤲😊"""),
    ("choyni", """🍵 "CHOYNI TO'LDIRIB QUYMA" irimining siri

Qadimda mezbon choyni oz-ozdan quyib, qayta-qayta to'ldirib turardi. Bu mehmonga: "O'tiring, suhbatimiz davom etsin" degani edi. To'la piyola esa "ichu, ketaver" ma'nosini bildirgan.

Bundan tashqari, limmo-lim issiq choy qo'lni kuydiradi va dasturxonga to'kiladi. Asl ma'nosi: mehmonni hurmat qil, unga e'tibor ber 😊"""),
    ("tuz", """🧂 "TUZ TO'KILSA, JANJAL BO'LADI" irimining siri

Qadimda tuz juda qimmat bo'lgan, uni karvonlar uzoq yo'ldan olib kelardi. To'kilgan tuzni qaytarib yig'ib bo'lmasdi, shuning uchun tuz to'kkan kishi uydagilardan dakki eshitardi.

Asl ma'nosi: ne'matni isrof qilma, tuzni hurmat qil! 😉"""),
    ("non", """🍞 "NONNI TESKARI QO'YMA" irimining siri

O'zbek xalqida non muqaddas, uni hurmat qilish odob hisoblanadi. Teskari qo'yilgan non dasturxonda yaxshi ko'rinmaydi, ustidagi naqsh va kunjutlar to'kilib ketadi.

"Baraka qochadi" deyilishining sababi: nonga hurmatsizlik qilmaslikka o'rgatish. Nonni doim yuzini tepaga qilib qo'ying! 😊"""),
]

DEFAULT = {
    "ANICOOK": "Retsept tez orada shu yerga yuboriladi! 🐧 Qaysi taom retsepti kerak? Shu yerga yozib qoldiring 👩‍🍳",
    "MAHALLA": "Bu irimning siri tez orada keladi! 😉 Sizning buvingiz qanday irim aytardi? Shu yerga yozing 👇",
}


def pick(table, caption):
    cap = (caption or "").lower()
    for key, text in table:
        if key in cap:
            return text
    return None


def get(url, token, **params):
    r = requests.get(url, params={"access_token": token, **params}, timeout=60)
    data = r.json()
    if "error" in data:
        raise RuntimeError(data["error"].get("message"))
    return data


def private_reply(user_id, token, comment_id, text):
    r = requests.post(f"{GRAPH}/{user_id}/messages", timeout=60,
                      params={"access_token": token},
                      json={"recipient": {"comment_id": comment_id},
                            "message": {"text": text}})
    data = r.json()
    if "error" in data:
        raise RuntimeError(data["error"].get("message"))
    return data


def public_reply(token, comment_id, text):
    requests.post(f"{GRAPH}/{comment_id}/replies", timeout=60,
                  params={"access_token": token, "message": text})


def run(dry=False):
    load_dotenv(ROOT / ".env")
    load_dotenv(ROOT.parent / ".env")
    STATE.parent.mkdir(exist_ok=True)
    done = set(STATE.read_text().split()) if STATE.exists() else set()
    new = []
    for acc, words in KEYWORDS.items():
        token = os.getenv(f"IG_TOKEN_{acc}")
        user = os.getenv(f"IG_USER_{acc}")
        if not token or not user:
            print(f"{acc}: no token, skipped")
            continue
        me = get(f"{GRAPH}/{user}", token, fields="username")["username"]
        media = get(f"{GRAPH}/{user}/media", token, limit=15,
                    fields="id,caption,comments.limit(50){id,text,username}")
        for m in media.get("data", []):
            table = RECIPES if acc == "ANICOOK" else IRIMS
            body = pick(table, m.get("caption")) or DEFAULT[acc]
            for c in m.get("comments", {}).get("data", []):
                cid, text = c["id"], (c.get("text") or "").lower()
                if cid in done or c.get("username") == me:
                    continue
                if not any(w in text for w in words):
                    continue
                print(f"{acc}: comment {cid} -> DM")
                if not dry:
                    try:
                        private_reply(user, token, cid, body + FOOTER[acc])
                        public_reply(token, cid, PUBLIC_REPLY[acc])
                    except RuntimeError as e:
                        print(f"  failed: {e}")
                        continue
                done.add(cid)
                new.append(cid)
    if new and not dry:
        STATE.write_text("\n".join(sorted(done)) + "\n")
    print(f"answered {len(new)} new comment(s)")


if __name__ == "__main__":
    run(dry="--dry" in sys.argv)
