import json
import os
import random
import uuid
from datetime import datetime, timedelta

def generate_mock_grievances():
    # 6 South Delhi sub-divisions
    blocks = ["Saket", "Hauz Khas", "Mehrauli", "Sangam Vihar", "Kalkaji", "Vasant Vihar"]

    # Categories
    categories = ["roads", "water", "education", "health", "sanitation"]

    # Deterministic Hotspots:
    
    # Hotspot 1: Broken Water Pipe / Water crisis in Sangam Vihar Block L (Water, High/Critical, 22 reports)
    sangam_vihar_water_templates = [
        # Bhojpuri
        "संगम विहार ब्लॉक L में पानी के पाइप टूट गइल बा, चार दिन से पानी बहता। बहुत दिक्कत बा।",
        "पाइप लाइन लीक बा संगम विहार में, गली में पूरा कीचड़ हो गइल बा।",
        "Sangam Vihar Block L me pani ka supply nahi aa raha h pipeline futne se.",
        "नल टूट गइल बा संगम विहार ब्लॉक L में, पानी पूरा बह के सड़क पर आ गइल बा।",
        "संगम विहार की गली में पानी बह रहा है, पीने का पानी बर्बाद हो रहा है।",
        # Hindi
        "संगम विहार के ब्लॉक L में मुख्य पेयजल पाइपलाइन फट गई है, जिससे पूरा पानी सड़कों पर बह रहा है।",
        "ब्लॉक L के पास पेयजल पाइप में बड़ा लीकेज है। कृपया इसे तुरंत ठीक करवाएं।",
        "पानी की बर्बादी हो रही है संगम विहार ब्लॉक L के पास, पाइप फटा हुआ है।",
        "पाइपलाइन टूटने से संगम विहार ब्लॉक L में पानी का भारी संकट खड़ा हो गया है।",
        "संगम विहार ब्लॉक L, मुख्य नाला और पानी की पाइपलाइन मिल गई है, गंदा बदबूदार पानी आ रहा है।",
        # English
        "Main drinking water pipeline burst near Block L in Sangam Vihar. Huge waste of water.",
        "Water supply is fully blocked in Sangam Vihar Block L due to a major pipe leakage.",
        "Leakage in water pipeline near Block L, roads are flooded with mud.",
        "Broken water pipe in Sangam Vihar area, please repair urgently.",
        "We are not getting clean water in Sangam Vihar Block L, pipe seems to be broken."
    ]

    # Hotspot 2: Potholes / damaged road near Saket Court link road (Roads, High, 16 reports)
    saket_road_templates = [
        # Bhojpuri
        "साकेत कोर्ट रोड पर बड़ा-बड़ा गड्ढा हो गइल बा, गाड़ी चलावे में डर लागत बा।",
        "सड़क टूटल बा साकेत कोर्ट रोड पर, रोज कौनों न कौनों गिरत बा।",
        "Saket court road par bahut kharab road hai, potholes hi potholes h.",
        "साकेत कोर्ट जाने वाली सड़क की हालत बहुत खराब है, एक्सीडेंट हो रहा है।",
        "साकेत कोर्ट वाली सड़क एकदम गड़बड़ हो गइल बा, पानी भर गइल बा गड्ढा में।",
        # Hindi
        "साकेत कोर्ट मार्ग पर गहरे गड्ढे हैं जिससे गाड़ियां दुर्घटनाग्रस्त हो रही हैं।",
        "साकेत कोर्ट रोड पर डामरीकरण टूटने से बड़े गड्ढे बन गए हैं, रात में चलना मुश्किल है।",
        "सड़क मरम्मत की आवश्यकता है, साकेत कोर्ट लिंक रोड पूरी तरह उखड़ चुका है।",
        "साकेत कोर्ट चौराहे से जाने वाली लिंक रोड बेहद खराब स्थिति में है।",
        "खतरनाक गड्ढे साकेत कोर्ट लिंक रोड पर, राहगीरों को चोट लग रही है।",
        # English
        "Severe potholes on Saket Court Road, causing frequent bike accidents.",
        "The road connecting Saket Metro to Saket Court is fully damaged and needs re-tarring.",
        "Dangerous road condition near Saket Court road due to deep craters.",
        "Requesting road repair for Saket Court Link Road, it is completely broken."
    ]

    # Hotspot 3: Broken toilet / Leaking roof at Mehrauli primary school (Education, Critical, 12 reports)
    mehrauli_edu_templates = [
        "महरौली के प्राथमिक विद्यालय के छत टपकता, लईकन के पढ़े में दिक्कत बा।",
        "स्कूल के छत से पानी चू रहा है महरौली में, बच्चे बैठ नहीं पा रहे हैं क्लास में।",
        "Primary school Mehrauli block me roof leak kar raha h barish me. Danger for kids.",
        "महरौली प्राइमरी स्कूल की छत से पानी गिर रहा है, स्कूल में ताला मारना पड़ा।",
        "Primary school roof leakage in Mehrauli, classroom walls are wet and unstable.",
        "महरौली सरकारी स्कूल की छत जर्जर हो गई है, बरसात में पानी टपकता है।"
    ]

    # Hotspot 4: Clogged drains and garbage pile in Hauz Khas Village (Sanitation, Medium/High, 18 reports)
    hk_san_templates = [
        "हौज खास विलेज में चारों तरफ कचरा फैलल बा, नाली बहत बा। बदबू आवत बा।",
        "कचरे का ढेर लग गया है हौज खास विलेज में, कोई सफाई करने नहीं आता।",
        "Hauz Khas Village sanitation condition is very bad, garbage dumping on road.",
        "हौज खास विलेज के पास नालियां जाम हैं, गंदा पानी सड़कों पर बह रहा है और बदबू आ रही है।",
        "Clogged drains and open garbage dumping near Hauz Khas Village.",
        "हौज खास में सफाई कर्मचारी नहीं आ रहे हैं, नालियां ओवरफ्लो हो रही हैं।"
    ]

    # Generic templates for random complaints
    generic_templates = {
        "water": [
            "हमारे गाँव {landmark} में पीने के पानी की भारी किल्लत है, नल जल योजना बंद पड़ी है।",
            "handpump kharab hai {landmark} block {block_name} me. Pani nahi nikal raha.",
            "{landmark} में पानी की पाइपलाइन लीक हो रही है, जिससे गंदा पानी घरों में आ रहा है।",
            "Drinking water supply is polluted in {landmark}, children are falling sick.",
            "{landmark} में लगे सरकारी कुएं का पानी गंदा हो गया है, सफाई की जरूरत है।"
        ],
        "roads": [
            "{landmark} में सड़क के बीचोबीच बड़ा गड्ढा है, कभी भी हादसा हो सकता है।",
            "street light is not working in {landmark}, full dark at night, risk of theft.",
            "{landmark} की सड़क बरसात के कारण पूरी तरह से कीचड़ में बदल गई है, पैदल चलना मुश्किल है।",
            "The connecting bridge near {landmark} is damaged and cracked. Needs verification.",
            "सड़क पर जलजमाव हो गया है {landmark} के पास, ड्रेनेज सिस्टम ब्लॉक है।"
        ],
        "education": [
            "{landmark} के सरकारी स्कूल में शौचालय की हालत बहुत खराब है, लड़कियां स्कूल नहीं आ पा रही हैं।",
            "No teacher has come to {landmark} primary school for the last 3 days.",
            "{landmark} विद्यालय में पीने के पानी की व्यवस्था नहीं है, बच्चे घर से पानी लाते हैं।",
            "School boundary wall collapsed in {landmark}, street dogs entering playground.",
            "सरकारी स्कूल {landmark} में ब्लैकबोर्ड और बेंच टूटे हुए हैं, मरम्मत की मांग।"
        ],
        "health": [
            "स्वास्थ्य केंद्र {landmark} पर ताला लटका रहता है, डॉक्टर कभी समय पर नहीं आते।",
            "No medicines available in primary health sub-center {landmark}.",
            "{landmark} डिस्पेंसरी में साफ सफाई की भारी कमी है, चारों तरफ गंदगी है।",
            "The emergency ambulance is not available at {landmark} health unit.",
            "{landmark} प्राथमिक स्वास्थ्य केंद्र में पीने के पानी और टॉयलेट की व्यवस्था बेहद खराब है।"
        ],
        "sanitation": [
            "{landmark} में कचरा उठाने वाली गाड़ी हफ्ते में सिर्फ एक बार आती है, सड़न फैल रही है।",
            "open sewer line is flowing near {landmark}, breeding mosquitoes.",
            "शौचालय ब्लॉक पड़ा हुआ है {landmark} सामुदायिक शौचालय में, सफाई कर्मचारी नदारद हैं।",
            "Garbage is being burned in the open near {landmark}, causing heavy breathing trouble.",
            "{landmark} में गंदे नाले की सफाई कई महीनों से नहीं हुई है, घरों में पानी घुस रहा है।"
        ]
    }

    # South Delhi landmarks per sub-division
    block_landmarks = {
        "Saket": ["Saket Court Road", "Saket Metro Station", "J-Block Market", "PVR Anupam complex", "Chilla ward"],
        "Hauz Khas": ["Hauz Khas Village", "HK Park Ring Road", "Kalu Sarai area", "NIFT border road", "IIT Flyover service lane"],
        "Mehrauli": ["Mehrauli Archaeological Park road", "Qutub Minar lane", "Ward 1 main street", "Chhatarpur border road", "Kishangarh Village"],
        "Sangam Vihar": ["Sangam Vihar Block L", "Sangam Vihar Block K", "Sangam Vihar main street", "Ratiya Marg", "Devli Extension"],
        "Kalkaji": ["Kalkaji Extension", "Lotus Temple road", "Nehru Place crossing", "Kalkaji Mandir lane", "G-Block Market"],
        "Vasant Vihar": ["Vasant Vihar Club road", "Basant Lok market", "Munirka DDA flats lane", "GBSS School Vasant Vihar", "Paschimi Marg"]
    }

    submissions = []
    current_time = datetime.now()

    # 1. Generate Hotspot 1 (Sangam Vihar Water): ~22 submissions
    for i in range(22):
        text = random.choice(sangam_vihar_water_templates)
        sub_time = current_time - timedelta(days=random.randint(0, 15), hours=random.randint(0, 23))
        msg_type = random.choice(["text", "text", "voice", "photo", "voice"])
        submissions.append({
            "submission_id": f"SUB-SVW-{100+i}",
            "user_id": f"USR-SV-{random.randint(1000, 9999)}",
            "timestamp": sub_time.isoformat(),
            "message_type": msg_type,
            "text_content": text,
            "media_path": f"/media/temp_voice_{i}.ogg" if msg_type == "voice" else (f"/media/temp_photo_{i}.jpg" if msg_type == "photo" else None),
            "mime_type": "audio/ogg" if msg_type == "voice" else ("image/jpeg" if msg_type == "photo" else None)
        })

    # 2. Generate Hotspot 2 (Saket Roads): ~16 submissions
    for i in range(16):
        text = random.choice(saket_road_templates)
        sub_time = current_time - timedelta(days=random.randint(0, 15), hours=random.randint(0, 23))
        msg_type = random.choice(["text", "photo", "photo", "video", "text"])
        submissions.append({
            "submission_id": f"SUB-SR-{100+i}",
            "user_id": f"USR-S-{random.randint(1000, 9999)}",
            "timestamp": sub_time.isoformat(),
            "message_type": msg_type,
            "text_content": text,
            "media_path": f"/media/temp_photo_s_{i}.jpg" if msg_type == "photo" else None,
            "mime_type": "image/jpeg" if msg_type == "photo" else None
        })

    # 3. Generate Hotspot 3 (Mehrauli Education): ~12 submissions
    for i in range(12):
        text = random.choice(mehrauli_edu_templates)
        sub_time = current_time - timedelta(days=random.randint(0, 10), hours=random.randint(0, 23))
        msg_type = random.choice(["text", "photo", "voice"])
        submissions.append({
            "submission_id": f"SUB-ME-{100+i}",
            "user_id": f"USR-M-{random.randint(1000, 9999)}",
            "timestamp": sub_time.isoformat(),
            "message_type": msg_type,
            "text_content": text,
            "media_path": f"/media/temp_school_{i}.jpg" if msg_type == "photo" else None,
            "mime_type": "image/jpeg" if msg_type == "photo" else None
        })

    # 4. Generate Hotspot 4 (Hauz Khas Sanitation): ~18 submissions
    for i in range(18):
        text = random.choice(hk_san_templates)
        sub_time = current_time - timedelta(days=random.randint(0, 12), hours=random.randint(0, 23))
        msg_type = random.choice(["text", "voice", "photo"])
        submissions.append({
            "submission_id": f"SUB-HKS-{100+i}",
            "user_id": f"USR-HK-{random.randint(1000, 9999)}",
            "timestamp": sub_time.isoformat(),
            "message_type": msg_type,
            "text_content": text,
            "media_path": f"/media/temp_garbage_{i}.jpg" if msg_type == "photo" else None,
            "mime_type": "image/jpeg" if msg_type == "photo" else None
        })

    # 5. Generate ~130 Generic Submissions
    for i in range(132):
        block = random.choice(blocks)
        category = random.choice(categories)
        landmark = random.choice(block_landmarks[block])
        
        # Avoid exact hotspot overrides
        if block == "Sangam Vihar" and category == "water" and landmark == "Sangam Vihar Block L":
            landmark = "Devli Extension"
        if block == "Saket" and category == "roads" and landmark == "Saket Court Road":
            landmark = "J-Block Market"
        if block == "Mehrauli" and category == "education" and landmark == "Qutub Minar lane":
            landmark = "Kishangarh Village"

        template = random.choice(generic_templates[category])
        text = template.format(landmark=landmark, block_name=block)
        
        sub_time = current_time - timedelta(days=random.randint(0, 29), hours=random.randint(0, 23))
        msg_type = random.choice(["text", "text", "voice", "photo"])
        
        submissions.append({
            "submission_id": f"SUB-GEN-{1000+i}",
            "user_id": f"USR-G-{random.randint(1000, 9999)}",
            "timestamp": sub_time.isoformat(),
            "message_type": msg_type,
            "text_content": text,
            "media_path": f"/media/generic_{i}.ogg" if msg_type == "voice" else None,
            "mime_type": "audio/ogg" if msg_type == "voice" else None
        })

    # Shuffle
    random.shuffle(submissions)
    
    output_dir = os.path.join("d:\\Coding\\people-priority-gemini\\src\\data")
    os.makedirs(output_dir, exist_ok=True)
    
    file_path = os.path.join(output_dir, "mock_submissions.json")
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(submissions, f, indent=2, ensure_ascii=False)
        
    print(f"Generated {len(submissions)} mock South Delhi grievances and wrote to {file_path}")

if __name__ == "__main__":
    generate_mock_grievances()
