_DEMO_LEXICON = {
    "ngo5": ["我", "I / me"],
    "nei5": ["你", "you"],
    "hou2": ["好", "good"],
    "hou2 hou2": ["很好", "very good"],
    "maa1": ["嗎", "question particle (yes/no)"],
    "ngo5 hou2": ["我好", "I am good"],
    "nei5 hou2": ["你好", "hello"],
    "zou2 san4": ["早晨", "good morning"],
    "m4 goi1": ["唔該", "thank you / excuse me"],
    "do1 ze6": ["多謝", "thank you"],
    "haa6 lou2": ["下路", "down the road / farewell"],
    "hai2 ni1 dou6": ["喺呢度", "here it is"],
    "hou2 di1 ge3 baan2 bun2": ["好啲嘅版本", "better version"],
}

_HIGH_FREQ_CHAR = {
    "sik6": ["食"],
    "zo2":  ["咗", "佐"],   # order matters
    "mei6": ["未"],
    "aa3":  ["呀", "吖"],
}

_VARIANT_TO_STANDARD = {
    '㛋': '你',
    '㝀': '好',
    '䒃': '好',
    '㐷': '你',
    '㑀': '太',
    '㖡': '夜',
    '啊': '呀',
    '㖸': '啦',
    '㼅': '講',  # gong2
    '㗈': '慢',  # maan6
    '㦱': '我',  # ngo5
    '呣': '唔',  # m4 (negator)
    '㔽': '有',  # jau5
    '㑄': '冇',  # mou5
    '㙤': '啦',  # laa1/laa3 SFP (喇/啦 family)
    "㓔": "謝",
    "㖝": "未",   # U+359D
    "㝝": "未",   # U+375D (some corpora use this one)
    "㝾": "咗",
    "㗎": "呀",
}

# Common conversational Cantonese idioms / set phrases.
# Keys are **standardized Hanzi** substrings or whole phrases (post-variant-normalization).
# Values are concise, idiomatic English renderings intended for UI display.
# Note: These entries are deliberately short and neutral; avoid romanization in values.
# This seed list covers ~130 high-frequency items; expand toward 300 over time.
_IDIOMATIC_MAP = {
    # Greetings / Farewells
    "你好": "hello",  # nei5 hou2
    "你好嗎": "how are you?",  # nei5 hou2 maa3
    "早晨": "good morning",  # zou2 san4
    "晏晝好": "good afternoon",  # ngaan3 zau3 hou2
    "晚上好": "good evening",  # maan5 seung6 hou2
    "再見": "goodbye",  # zoi3 gin3
    "拜拜": "bye",  # baai1 baai3
    "一陣見": "see you in a bit",  # jat1 zan6 gin3
    "聽日見": "see you tomorrow",  # ting1 jat6 gin3
    "改天見": "see you another day",  # goi2 tin1 gin3
    "晚安": "good night",  # maan5 on1

    # Thanks / Apologies / Politeness
    "唔該": "thanks / excuse me",  # m4 goi1
    "唔該晒": "thanks a lot",  # m4 goi1 saai3
    "多謝": "thank you",  # do1 ze6
    "多謝晒": "thank you very much",  # do1 ze6 saai3
    "唔使客氣": "you’re welcome",  # m4 sai2 haak3 hei3
    "唔使啦": "no need",  # m4 sai2 laa1
    "唔好意思": "sorry / excuse me",  # m4 hou2 ji3 si1
    "對唔住": "sorry",  # deoi3 m4 zyu6
    "麻煩你": "please / could you",  # maa4 faan4 nei5
    "勞煩你": "please / sorry to trouble you",  # lou4 faan4 nei5

    # Affirmation / Negation / Modality
    "係呀": "yes",  # hai6 aa3
    "唔係呀": "no",  # m4 hai6 aa3
    "係唔係": "is that right? / really?",  # hai6 m4 hai6
    "得唔得": "okay? possible?",  # dak1 m4 dak1
    "得啦": "that’s fine",  # dak1 laa1
    "好啦": "alright",  # hou2 laa1
    "算啦": "forget it",  # syun3 laa1
    "唔緊要": "it’s okay",  # m4 gan2 jiu3
    "唔緊要啦": "it’s okay / never mind",
    "唔緊要㖸": "it’s okay / never mind",
    "冇問題": "no problem",  # mou5 man6 tai4
    "冇所謂": "doesn’t matter",  # mou5 so2 wai6
    "可以嗎": "is that okay?",  # ho2 ji5 maa3
    "可唔可以": "could you / may I",  # ho2 m4 ho2 ji5
    "要唔要": "do you want",  # jiu3 m4 jiu3
    "使唔使": "do we need to",  # sai2 m4 sai2
    "有冇": "is there / do you have",  # jau5 mou5

    # Basic Q-words
    "邊度": "where",  # bin1 dou6
    "邊個": "who",  # bin1 go3
    "幾時": "when",  # gei2 si4
    "點樣": "how",  # dim2 joeng6
    "點解": "why",  # dim2 gaai2
    "點呀": "how’s it going?",  # dim2 aa3
    "做咩": "what’s up?",  # zou6 me1
    "做乜嘢": "what are you doing?",  # zou6 mat1 je5

    # Time / Routine
    "今日": "today",  # gam1 jat6
    "聽日": "tomorrow",  # ting1 jat6
    "琴日": "yesterday",  # kam4 jat6
    "而家": "now",  # ji4 gaa1
    "陣間": "later",  # zan6 gaan1
    "頭先": "just now",  # tau4 sin1
    "啱啱": "just now",  # ngaam1 ngaam1
    "遲啲": "later on",  # ci4 di1
    "早啲": "earlier",  # zou2 di1
    "快啲": "faster / hurry up",  # faai3 di1

    # Common situational phrases
    "等等": "wait a moment",  # dang2 dang2
    "等一等": "just a moment",  # dang2 jat1 dang2
    "等陣": "hold on a sec",  # dang2 zan6
    "等我": "wait for me",  # dang2 ngo5
    "小心": "be careful",  # siu2 sam1
    "慢慢": "take your time",  # maan6 maan6
    "唔好啦": "better not",  # m4 hou2 laa1
    "唔該幫手": "please help",  # m4 goi1 bong1 sau2
    "幫下手": "give me a hand",  # bong1 haa5 sau2
    "幫下忙": "lend a hand",  # bong1 haa5 mong4
    "唔該借借": "excuse me (passing)",  # m4 goi1 ze3 ze3


    # Eating / Drinking
    "食咗未": "have you eaten yet?",  # sik6 zo2 mei6
    "食咗飯未呀": "Have you eaten yet?",   # sik6 zo2 faan6 mei6 aa3
    "你食咗飯未呀": "Have you eaten yet?",    # nei5 sik6 zo2 faan6 mei6 aa3
    "食飯": "have a meal",  # sik6 faan6
    "開飯": "time to eat",  # hoi1 faan6
    "食唔食": "do you want to eat?",  # sik6 m4 sik6
    "飲唔飲": "do you want a drink?",  # jam2 m4 jam2
    "好味": "tasty",  # hou2 mei6
    "唔好食": "not tasty",  # m4 hou2 sik6
    "加餸": "add more dishes",  # gaa1 sung3
    "買外賣": "get takeaway",  # maai5 ngoi6 maai6

    # Feelings / Health
    "開心": "happy",  # hoi1 sam1
    "唔開心": "unhappy",  # m4 hoi1 sam1
    "好攰": "tired",  # hou2 gui6
    "好累": "tired",  # hou2 leoi6
    "肚餓": "hungry",  # tou5 ngo6
    "口渴": "thirsty",  # hau2 hot3
    "唔舒服": "unwell",  # m4 syu1 fuk6
    "有啲唔舒服": "feeling a bit unwell",  # jau5 di1 m4 syu1 fuk6
    "冇心機": "no energy / no mood",  # mou5 sam1 gei1
    "嬲喇": "I’m angry",  # nau1 laa3
    "激死": "so annoyed",  # gik1 sei2

    # Weather / Outside
    "落雨": "it’s raining",  # lok6 jyu5
    "落大雨": "it’s pouring",  # lok6 daai6 jyu5
    "出太陽": "sunny",  # ceot1 taai3 joeng4
    "好熱": "very hot",  # hou2 jit6
    "好凍": "very cold",  # hou2 dung3
    "好涼": "cool",  # hou2 loeng4

    # Movement / Location
    "出街": "go out",  # ceot1 gaai1
    "出去": "go out",  # ceot1 heoi3
    "返屋企": "go home",  # faan1 uk1 kei2
    "返工": "go to work",  # faan1 gung1
    "放工": "get off work",  # fong3 gung1
    "返學": "go to school",  # faan1 hok6
    "放學": "finish school",  # fong3 hok6
    "喺度": "here",  # hai2 dou6
    "唔喺度": "not here",  # m4 hai2 dou6
    "喺邊": "where is …?",  # hai2 bin1

    # Money / Buying
    "幾錢": "how much is it?",  # gei2 cin2
    "平啲得唔得": "can it be cheaper?",  # peng4 di1 dak1 m4 dak1
    "貴咗": "that’s expensive",  # gwai3 zo2
    "抵唔抵": "is it worth it?",  # dai2 m4 dai2
    "埋單": "the bill, please",  # maai4 daan1

    # Phone / Tech / Arrange
    "打俾你": "call you",  # daa2 bei2 nei5
    "打電話": "make a call",  # daa2 din6 waa2
    "覆我": "reply to me",  # fuk1 ngo5
    "留個言": "leave a message",  # lau4 go3 jin4
    "約時間": "set a time",  # joek3 si4 gaan3
    "改時間": "reschedule",  # goi2 si4 gaan3

    # Understanding / Info
    "明唔明": "do you understand?",  # ming4 m4 ming4
    "明白": "got it / understood",  # ming4 baak6
    "唔太明": "not quite clear",  # m4 taai3 ming4
    "解釋下": "explain a bit",  # gaai2 sik1 haa5
    "講多次": "say it again",  # gong2 do1 ci3

    # Agreement / Preference
    "我覺得": "I think",  # ngo5 gok3 dak1
    "我唔覺得": "I don’t think so",  # ngo5 m4 gok3 dak1
    "我鍾意": "I like it",  # ngo5 zung1 ji3
    "我唔鍾意": "I don’t like it",  # ngo5 m4 zung1 ji3
    "算我一份": "count me in",  # syun3 ngo5 jat1 fan6
    "唔好意思打擾": "sorry to bother you",  # m4 hou2 ji3 si1 daa2 jiu2

    # Travel / Direction
    "去邊": "where to go?",  # heoi3 bin1
    "點去": "how to get there?",  # dim2 heoi3
    "行過去": "walk over",  # haang4 gwo3 heoi3
    "搭車": "take transport",  # daap3 ce1
    "塞車": "traffic jam",  # sak1 ce1
    "迷路": "lost",  # mai4 lou6

    # Common discourse markers
    "其實": "actually",  # kei4 sat6
    "咁樣": "like this / so",  # gam2 joeng6
    "即係": "that is / means",  # zik1 hai6
    "不如": "how about …",  # bat1 jyu4
    "或者": "or maybe",  # waak6 ze2
    "因為": "because",  # jan1 wai6
    "所以": "so / therefore",  # so2 ji5
    "如果": "if",  # jyu4 gwo2
    "雖然": "although",  # seoi1 jin4

    # Simple household / daily
    "開燈": "turn on the light",  # hoi1 dang1
    "熄燈": "turn off the light",  # sik1 dang1
    "開窗": "open the window",  # hoi1 coeng1
    "關窗": "close the window",  # gwaan1 coeng1
    "開冷氣": "turn on the AC",  # hoi1 laang5 hei3
    "關冷氣": "turn off the AC",  # gwaan1 laang5 hei3

    # Study / Work bits
    "做功課": "do homework",  # zou6 gung1 fo3
    "交功課": "hand in homework",  # gaau1 gung1 fo3
    "開會": "have a meeting",  # hoi1 wui2
    "收工": "finish work",  # sau1 gung1
    "OT": "overtime",  # O T

    # Health / Safety quickies
    "戴口罩": "wear a mask",  # daai3 hau2 zaau3
    "洗手": "wash hands",  # sai2 sau2
    "量體溫": "take temperature",  # loeng4 tai2 wan1

    # Family / Social
    "探下你": "drop by to see you",  # taam3 haa5 nei5
    "食飯先": "let’s eat first",  # sik6 faan6 sin1
    "飲茶": "dim sum / yum cha",  # jam2 caa4

    # Common idiomatic structures
    "冇得傾": "nothing to discuss / non‑negotiable",  # mou5 dak1 king1
    "講笑啫": "just kidding",  # gong2 siu3 ze1
    "講真": "to be honest",  # gong2 zan1
    "認真": "seriously",  # jing6 zan1
    "都可以": "that’s also fine",  # dou1 ho2 ji5
    "未必": "not necessarily",  # mei6 bat1

    # Targeted idioms
    "好耐冇見": "long time no see",  # hou2 noi6 mou5 gin3
    "今日太夜": "it’s too late today",  # gam1 jat6 taai3 je6
    "收皮啦": "cut it out / give it a rest",  # sau1 pei4 laa1
    "咪住先": "hold on a second",  # mai1 zyu6 sin1

    # --- Common conversational / reassurance / requests ---
    "得未呀":   "is it ready yet? / done yet?",             # dak1 mei6 aa3
    "算吧啦":   "forget it / let it be",                     # syun3 baa1 laa1
    "唔駛驚":   "don't worry / no need to be afraid / to need not",        # m4 sai2 geng1
    "搞掂啦":   "all sorted / it's done / fixed",            # gaau2 dim6 laa1
    "䍻㸭啦":    "go ahead",                                 # syun3 baa1 laa1

    # --- Additional common conversational phrases (batch add) ---
    "靚唔靚": "is it nice?",  # leng3 m4 leng3
    "夠唔夠": "is it enough?",  # gau3 m4 gau3
    "啱唔啱": "is that right?",  # ngaam1 m4 ngaam1
    "係咁先啦": "that’s it for now / let’s leave it here",  # hai6 gam2 sin1 laa1
    "咁都得": "that works too",  # gam2 dou1 dak1
    "差唔多啦": "that’s about it / almost there",  # caa1 m4 do1 laa1
    "唔好意思呀": "sorry (soft) / excuse me",  # m4 hou2 ji3 si1 aa3
    "麻煩晒": "much obliged / thanks a lot",  # maa4 faan4 saai3
    "唔該等一等": "please wait a moment",  # m4 goi1 dang2 jat1 dang2
    "等我一陣": "give me a second",  # dang2 ngo5 jat1 zan6
    "慢慢嚟": "take it easy / no rush",  # maan6 maan6 lai4
    "小心啲": "be more careful",  # siu2 sam1 di1
    "早抖啦": "sleep early / good night",  # zou2 tau2 laa1
    "行啦": "let’s go",  # haang4 laa1
    "走啦": "let’s go",  # zau2 laa1
    "算數啦": "forget it then",  # syun3 sou3 laa1
    "無所謂啦": "doesn’t matter then",  # mou5 so2 wai6 laa1
    "唔使客氣啦": "you’re welcome (casual)",  # m4 sai2 haak3 hei3 laa1
    "唔好客氣": "don’t be so polite",  # m4 hou2 haak3 hei3
    "唔好意思遲到": "sorry I’m late",  # m4 hou2 ji3 si1 ci4 dou3
    "唔該開門": "please open the door",  # m4 goi1 hoi1 mun4
    "唔該關門": "please close the door",  # m4 goi1 gwaan1 mun4
    "唔該畀張單": "the bill, please",  # m4 goi1 bei2 zoeng1 daan1
    "貴唔貴": "is it expensive?",  # gwai3 m4 gwai3
    "平唔平": "is it cheap?",  # peng4 m4 peng4
    "幾耐": "how long?",  # gei2 noi6
    "幾多": "how many / how much?",  # gei2 do1
    "幾多錢": "how much is it?",  # gei2 do1 cin2
    "等陣先": "hold on a second",  # dang2 zan6 sin1
    "等陣啦": "one moment please",  # dang2 zan6 laa1
    "慳啲用": "use it sparingly",  # haan1 di1 jung6
    "夠啦": "that’s enough",  # gau3 laa1
    "未夠喎": "not enough yet",  # mei6 gau3 wo3
    "唔該借過": "excuse me (let me pass)",  # m4 goi1 ze3 gwo3
    "唔好郁": "don’t move",  # m4 hou2 juk1
    "唔好走": "don’t go",  # m4 hou2 zau2
    "唔好嘈": "keep it down / don’t be noisy",  # m4 hou2 cou4
    "唔好意思，唔明": "sorry, I don’t understand",  # m4 hou2 ji3 si1, m4 ming4
    "聽唔到": "can’t hear",  # teng1 m4 dou2
    "睇唔到": "can’t see",  # tai2 m4 dou2
    "搞唔掂": "can’t handle it / can’t fix it",  # gaau2 m4 dim6
    "冇所謂喇": "doesn’t matter (spoken)",  # mou5 so2 wai6 laa3
    "我嚟啦": "I’m coming",  # ngo5 lai4 laa1
    "返嚟啦": "come back",  # faan1 lai4 laa1
    "出嚟啦": "come out",  # ceot1 lai4 laa1
    "入去啦": "go in",  # jap6 heoi3 laa1
    "費事啦": "better not / no need (to avoid trouble)",  # fai3 si6 laa1
    "唔係幾好": "not very good",  # m4 hai6 gei2 hou2
    "點算好": "what should I do?",  # dim2 syun3 hou2
    "講清楚啲": "explain more clearly",  # gong2 cing1 co2 di1
    "我㤅你": "I love you.",
    "你㐓唔㐓㕥㨍我[aa3?]": "Can you help me?",
    "聼日䵧講啦": "We'll talk again tomorrow.",
    "我唔喺屋企啦": "I’m not at home.",
    "你好嘢": "well done / nice one",  # nei5 hou2 je5
    "咁啱": "what a coincidence / just right",  # gam3 ngaam1
    "抵死": "so funny / hilarious",  # dai2 sei2
    "有心啦": "thanks for the thought / that’s kind of you",  # jau5 sam1 laa1
    "行開啲": "move aside a bit",  # haang4 hoi1 di1
    "好多謝": "thank you very much",  # hou2 do1 ze6
    "食咗未呀": "Have you eaten yet"   # sik6 zo2 mei6 aa3
}

_DO_NOT_ENRICH = {
    "happy", "thanks", "thank you", "sorry", "yes", "no", "okay", "ok",
    "sure", "fine", "great", "cool", "hello", "hi", "bye", "good", "bad",
    "busy", "free"
}

_GENERIC_SENSE_WORDS = {
    # time
    "today","yesterday","tomorrow","now","then","later","earlier","tonight","morning",
    "afternoon","evening","night","day","year","month","week","hour","minute",
    # basic qualities / polarity
    "very","really","quite","too","more","less","good","bad","big","small","long","short","early","late","hot","cold","cool","warm",
    # people / pronouns / roles (generic)
    "people","person","man","woman","male","female","someone","everyone",
    # actions (overly broad verbs)
    "be","is","are","am","was","were","to be","do","did","does","make","take","have","get","go","come","say","speak","talk",
    "see","look","watch","hear","listen","think","know","want","need","like","love","give","put","use","work","eat","drink",
    # existence / modality / negation
    "there is","there are","some","any","none","not","no","never","always","maybe","perhaps","can","cannot","can’t","must","should","could",
    # objects / vague nouns
    "thing","stuff","something","nothing","everything",
    # place / direction (generic)
    "here","there","inside","outside","up","down","left","right",
    # frequency / amount
    "often","sometimes","seldom","rarely","always","enough","many","much","few","little", "late",
}
