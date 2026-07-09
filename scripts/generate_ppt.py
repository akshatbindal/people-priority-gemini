import os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE

def create_presentation():
    prs = Presentation()
    
    # Slide Dimensions (16:9 widescreen default is usually 10 x 5.625 inches)
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    
    # Style constants
    BG_COLOR = RGBColor(15, 23, 42)      # Slate 900
    TEXT_MAIN = RGBColor(248, 250, 252)  # Slate 50
    TEXT_MUTED = RGBColor(148, 163, 184) # Slate 400
    ACCENT_TEAL = RGBColor(14, 165, 233) # Sky 500
    ACCENT_GOLD = RGBColor(234, 179, 8)  # Amber 500
    CARD_BG = RGBColor(30, 41, 59)       # Slate 800

    def apply_dark_background(slide):
        background = slide.background
        fill = background.fill
        fill.solid()
        fill.fore_color.rgb = BG_COLOR

    def add_slide_header(slide, title_text, category_text="PEOPLE'S PRIORITIES"):
        # Category tag
        cat_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.4), Inches(11.7), Inches(0.4))
        tf_cat = cat_box.text_frame
        tf_cat.word_wrap = True
        p_cat = tf_cat.paragraphs[0]
        p_cat.text = category_text.upper()
        p_cat.font.size = Pt(10)
        p_cat.font.bold = True
        p_cat.font.color.rgb = ACCENT_TEAL
        p_cat.font.name = "Arial"
        
        # Main Title
        title_box = slide.shapes.add_textbox(Inches(0.8), Inches(0.7), Inches(11.7), Inches(0.8))
        tf_title = title_box.text_frame
        tf_title.word_wrap = True
        p_title = tf_title.paragraphs[0]
        p_title.text = title_text
        p_title.font.size = Pt(32)
        p_title.font.bold = True
        p_title.font.color.rgb = TEXT_MAIN
        p_title.font.name = "Arial"

    blank_slide_layout = prs.slide_layouts[6]

    # ==========================================
    # SLIDE 1: Title Slide (Dark Cover)
    # ==========================================
    slide_1 = prs.slides.add_slide(blank_slide_layout)
    apply_dark_background(slide_1)
    
    # Large Cover Title Box
    cover_box = slide_1.shapes.add_textbox(Inches(1.0), Inches(2.0), Inches(11.3), Inches(3.5))
    tf = cover_box.text_frame
    tf.word_wrap = True
    
    p_tag = tf.paragraphs[0]
    p_tag.text = "AI-POWERED CONSTITUENCY DEVELOPMENT RANKING PLATFORM"
    p_tag.font.size = Pt(12)
    p_tag.font.bold = True
    p_tag.font.color.rgb = ACCENT_TEAL
    p_tag.font.name = "Arial"
    p_tag.space_after = Pt(20)
    
    p_title = tf.add_paragraph()
    p_title.text = "People's Priorities"
    p_title.font.size = Pt(64)
    p_title.font.bold = True
    p_title.font.color.rgb = TEXT_MAIN
    p_title.font.name = "Arial"
    
    p_sub = tf.add_paragraph()
    p_sub.text = "Bridging citizen voice and municipal data to optimize public spending."
    p_sub.font.size = Pt(20)
    p_sub.font.color.rgb = TEXT_MUTED
    p_sub.font.name = "Arial"
    p_sub.space_before = Pt(10)

    # ==========================================
    # SLIDE 2: The Problem
    # ==========================================
    slide_2 = prs.slides.add_slide(blank_slide_layout)
    apply_dark_background(slide_2)
    add_slide_header(slide_2, "The Core Challenges")
    
    # 3 Column layout for the challenges
    col_width = Inches(3.6)
    col_gap = Inches(0.4)
    left_margin = Inches(0.8)
    top_pos = Inches(2.0)
    height = Inches(4.5)
    
    problems = [
        {
            "num": "01",
            "title": "Anecdotal Prioritization",
            "desc": "Constituency development funds (MPLADS) are often allocated based on noisy feedback or political bias, rather than objective public demand and real infrastructure deficits."
        },
        {
            "num": "02",
            "title": "Disconnected Public Data",
            "desc": "Demographics, census profiles, local density maps, and historical spending audits exist in separate silos. They are rarely cross-referenced against incoming citizen demands."
        },
        {
            "num": "03",
            "title": "Language & Dialect Barriers",
            "desc": "Reports arrive in various languages or local spoken dialects (e.g. Bhojpuri, Hindi). Parsing, translating, and deduplicating these manually is slow, error-prone, and expensive."
        }
    ]
    
    for idx, prob in enumerate(problems):
        x_pos = left_margin + idx * (col_width + col_gap)
        
        # Add Card Shape
        shape = slide_2.shapes.add_shape(MSO_SHAPE.RECTANGLE, x_pos, top_pos, col_width, height)
        shape.fill.solid()
        shape.fill.fore_color.rgb = CARD_BG
        shape.line.color.rgb = CARD_BG
        
        # Text Frame
        tb = slide_2.shapes.add_textbox(x_pos + Inches(0.2), top_pos + Inches(0.2), col_width - Inches(0.4), height - Inches(0.4))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_num = tf.paragraphs[0]
        p_num.text = prob["num"]
        p_num.font.size = Pt(36)
        p_num.font.bold = True
        p_num.font.color.rgb = ACCENT_TEAL
        p_num.space_after = Pt(10)
        
        p_title = tf.add_paragraph()
        p_title.text = prob["title"]
        p_title.font.size = Pt(20)
        p_title.font.bold = True
        p_title.font.color.rgb = TEXT_MAIN
        p_title.space_after = Pt(15)
        
        p_desc = tf.add_paragraph()
        p_desc.text = prob["desc"]
        p_desc.font.size = Pt(14)
        p_desc.font.color.rgb = TEXT_MUTED

    # ==========================================
    # SLIDE 3: The Solution
    # ==========================================
    slide_3 = prs.slides.add_slide(blank_slide_layout)
    apply_dark_background(slide_3)
    add_slide_header(slide_3, "AI-Driven Pipeline")
    
    # 4 Steps Horizontal flow
    step_width = Inches(2.6)
    step_gap = Inches(0.4)
    step_left = Inches(0.8)
    step_top = Inches(2.5)
    step_height = Inches(3.8)
    
    steps = [
        {
            "step": "Intake",
            "subtitle": "Telegram Webhook",
            "body": "Citizens submit voice notes, photos, or text to a channel. The system immediately captures inputs asynchronously via GCP Pub/Sub."
        },
        {
            "step": "Ingestion",
            "subtitle": "Gemini 3.1-Flash-Lite",
            "body": "Transcribes audio, translates dialects, extracts metadata (Category, Urgency), and maps location coordinates to sub-divisions."
        },
        {
            "step": "Deduplication",
            "subtitle": "Semantic Clustering",
            "body": "GenAI compares new complaints with logged issues. It clusters duplicates to calculate the real citizen demand signal."
        },
        {
            "step": "Prioritization",
            "subtitle": "Scoring & Justification",
            "body": "Ranks issues using census indices and spending histories. Gemini generates a plain-text justification for the scoring."
        }
    ]
    
    for idx, step in enumerate(steps):
        x_pos = step_left + idx * (step_width + step_gap)
        
        # Draw step card
        shape = slide_3.shapes.add_shape(MSO_SHAPE.RECTANGLE, x_pos, step_top, step_width, step_height)
        shape.fill.solid()
        shape.fill.fore_color.rgb = CARD_BG
        shape.line.color.rgb = ACCENT_TEAL if idx == 1 or idx == 2 else CARD_BG
        
        tb = slide_3.shapes.add_textbox(x_pos + Inches(0.15), step_top + Inches(0.2), step_width - Inches(0.3), step_height - Inches(0.4))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_hdr = tf.paragraphs[0]
        p_hdr.text = f"Step {idx+1}: {step['step']}"
        p_hdr.font.size = Pt(16)
        p_hdr.font.bold = True
        p_hdr.font.color.rgb = ACCENT_TEAL
        p_hdr.space_after = Pt(5)
        
        p_sub = tf.add_paragraph()
        p_sub.text = step["subtitle"]
        p_sub.font.size = Pt(12)
        p_sub.font.bold = True
        p_sub.font.color.rgb = TEXT_MAIN
        p_sub.space_after = Pt(15)
        
        p_body = tf.add_paragraph()
        p_body.text = step["body"]
        p_body.font.size = Pt(11)
        p_body.font.color.rgb = TEXT_MUTED

    # ==========================================
    # SLIDE 4: The Prioritization Algorithm
    # ==========================================
    slide_4 = prs.slides.add_slide(blank_slide_layout)
    apply_dark_background(slide_4)
    add_slide_header(slide_4, "Evidence-Based Scoring Engine")
    
    # Left Box: Formula & Sliders
    left_box = slide_4.shapes.add_textbox(Inches(0.8), Inches(2.0), Inches(5.5), Inches(4.5))
    tf_l = left_box.text_frame
    tf_l.word_wrap = True
    
    p_fm_hdr = tf_l.paragraphs[0]
    p_fm_hdr.text = "The Prioritization Formula"
    p_fm_hdr.font.size = Pt(22)
    p_fm_hdr.font.bold = True
    p_fm_hdr.font.color.rgb = ACCENT_TEAL
    p_fm_hdr.space_after = Pt(15)
    
    p_fm = tf_l.add_paragraph()
    p_fm.text = "Priority Score (100) =\n35% Demand + 35% Deprivation + 15% Density + 15% MPLADS Gap"
    p_fm.font.size = Pt(16)
    p_fm.font.bold = True
    p_fm.font.color.rgb = TEXT_MAIN
    p_fm.space_after = Pt(20)
    
    p_fm_desc = tf_l.add_paragraph()
    p_fm_desc.text = "• Citizen Demand (35%): Frequency of unique citizen complaints.\n• Infrastructure Deprivation (35%): NITI Aayog deficit indices.\n• Population Density (15%): Census density prioritizes dense slums.\n• MPLADS Gap (15%): Funding gaps boost under-served divisions."
    p_fm_desc.font.size = Pt(13)
    p_fm_desc.font.color.rgb = TEXT_MUTED
    p_fm_desc.space_after = Pt(20)
    
    # Right Box: Dynamic Tuner Card
    right_card = slide_4.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(6.8), Inches(2.0), Inches(5.7), Inches(4.5))
    right_card.fill.solid()
    right_card.fill.fore_color.rgb = CARD_BG
    right_card.line.color.rgb = CARD_BG
    
    right_box = slide_4.shapes.add_textbox(Inches(7.0), Inches(2.2), Inches(5.3), Inches(4.1))
    tf_r = right_box.text_frame
    tf_r.word_wrap = True
    
    p_tun_hdr = tf_r.paragraphs[0]
    p_tun_hdr.text = "Dashboard Interactive Features"
    p_tun_hdr.font.size = Pt(22)
    p_tun_hdr.font.bold = True
    p_tun_hdr.font.color.rgb = TEXT_MAIN
    p_tun_hdr.space_after = Pt(15)
    
    p_tun_body = tf_r.add_paragraph()
    p_tun_body.text = "• Dynamic Tuning: Sliders on the dashboard allow the MP to modify priority weights on the fly. The dashboard automatically normalizes slider weights to 100% and recalculates rankings instantly.\n\n• AI Justifications: Renders a transparent plain-language summary for why each project is ranked at its position, citing actual deprivation and density metrics.\n\n• Interactive Leaflet Maps: Plots issues in color-coded categories (Water, Roads, Sanitation, Health, Education) scaled by priority."
    p_tun_body.font.size = Pt(13)
    p_tun_body.font.color.rgb = TEXT_MUTED

    # ==========================================
    # SLIDE 5: Technology Stack
    # ==========================================
    slide_5 = prs.slides.add_slide(blank_slide_layout)
    apply_dark_background(slide_5)
    add_slide_header(slide_5, "Cloud-Native Architecture")
    
    # 3 columns for tech layers
    col_width_5 = Inches(3.6)
    col_gap_5 = Inches(0.4)
    left_margin_5 = Inches(0.8)
    top_pos_5 = Inches(2.0)
    height_5 = Inches(4.5)
    
    tech_layers = [
        {
            "title": "Serverless Compute & Queue",
            "accent": "Google Cloud Run & Pub/Sub",
            "items": [
                "Dashboard and bot webhooks hosted on Cloud Run.",
                "Scales down to 0 instances when idle ($0/month hosting).",
                "Pub/Sub buffers incoming Telegram traffic to handle high-concurrency spikes without timeouts."
            ]
        },
        {
            "title": "Generative AI Core",
            "accent": "Gemini 3.1-Flash-Lite",
            "items": [
                "Bilingual text & voice extraction.",
                "Low-cost, high-speed execution.",
                "Structured schema outputs (JSON Mappings) directly feeding database writes.",
                "Semantic compare queries for clustering duplicate complaints."
            ]
        },
        {
            "title": "Serverless Database & UI",
            "accent": "Cloud Firestore & Leaflet.js",
            "items": [
                "Cloud Firestore Native mode stores demographics, spending records, and complaints.",
                "Free-tier compliant database with sub-10ms transactional writes.",
                "Jinja2, vanilla JS, and CSS custom properties create a responsive, dark-mode glassmorphic interface."
            ]
        }
    ]
    
    for idx, layer in enumerate(tech_layers):
        x_pos = left_margin_5 + idx * (col_width_5 + col_gap_5)
        
        # Shape
        shape = slide_5.shapes.add_shape(MSO_SHAPE.RECTANGLE, x_pos, top_pos_5, col_width_5, height_5)
        shape.fill.solid()
        shape.fill.fore_color.rgb = CARD_BG
        shape.line.color.rgb = CARD_BG
        
        tb = slide_5.shapes.add_textbox(x_pos + Inches(0.2), top_pos_5 + Inches(0.2), col_width_5 - Inches(0.4), height_5 - Inches(0.4))
        tf = tb.text_frame
        tf.word_wrap = True
        
        p_title = tf.paragraphs[0]
        p_title.text = layer["title"]
        p_title.font.size = Pt(18)
        p_title.font.bold = True
        p_title.font.color.rgb = TEXT_MAIN
        p_title.space_after = Pt(5)
        
        p_acc = tf.add_paragraph()
        p_acc.text = layer["accent"]
        p_acc.font.size = Pt(14)
        p_acc.font.bold = True
        p_acc.font.color.rgb = ACCENT_TEAL
        p_acc.space_after = Pt(15)
        
        for item in layer["items"]:
            p_item = tf.add_paragraph()
            p_item.text = f"• {item}"
            p_item.font.size = Pt(11)
            p_item.font.color.rgb = TEXT_MUTED
            p_item.space_after = Pt(8)

    # ==========================================
    # SLIDE 6: Business Value & Scale
    # ==========================================
    slide_6 = prs.slides.add_slide(blank_slide_layout)
    apply_dark_background(slide_6)
    add_slide_header(slide_6, "Business Value & National Scale")
    
    # 2 large blocks
    col_w = Inches(5.6)
    col_h = Inches(4.5)
    
    # Left Block: Business Value
    card_l = slide_6.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(2.0), col_w, col_h)
    card_l.fill.solid()
    card_l.fill.fore_color.rgb = CARD_BG
    card_l.line.color.rgb = CARD_BG
    
    tb_l = slide_6.shapes.add_textbox(Inches(1.0), Inches(2.2), col_w - Inches(0.4), col_h - Inches(0.4))
    tf_l = tb_l.text_frame
    tf_l.word_wrap = True
    
    p_l_hdr = tf_l.paragraphs[0]
    p_l_hdr.text = "Key Business Values"
    p_l_hdr.font.size = Pt(22)
    p_l_hdr.font.bold = True
    p_l_hdr.font.color.rgb = ACCENT_TEAL
    p_l_hdr.space_after = Pt(15)
    
    p_l_body = tf_l.add_paragraph()
    p_l_body.text = "• Optimized Spend: Channels public funds (like MPLADS) to the most critically deprived wards, backed by objective census numbers rather than anecdotal noise.\n\n• High Public Trust: Standardized ticket confirmation receipts sent directly to citizens. Transparent prioritization logic builds administrative accountability.\n\n• Zero Maintenance Cost: Deployed on 100% GCP free-tier components, scaling to $0/month when idle."
    p_l_body.font.size = Pt(14)
    p_l_body.font.color.rgb = TEXT_MUTED
    
    # Right Block: Scaling Roadmap
    card_r = slide_6.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(6.8), Inches(2.0), col_w, col_h)
    card_r.fill.solid()
    card_r.fill.fore_color.rgb = CARD_BG
    card_r.line.color.rgb = CARD_BG
    
    tb_r = slide_6.shapes.add_textbox(Inches(7.0), Inches(2.2), col_w - Inches(0.4), col_h - Inches(0.4))
    tf_r = tb_r.text_frame
    tf_r.word_wrap = True
    
    p_r_hdr = tf_r.paragraphs[0]
    p_r_hdr.text = "Scale Roadmap (All India)"
    p_r_hdr.font.size = Pt(22)
    p_r_hdr.font.bold = True
    p_r_hdr.font.color.rgb = ACCENT_GOLD
    p_r_hdr.space_after = Pt(15)
    
    p_r_body = tf_r.add_paragraph()
    p_r_body.text = "• Tenant-Agnostic: No hardcoded regions. An MP selects their state/constituency in configuration settings, and the app automatically provisions coordinates and details.\n\n• BigQuery National Registry: Joins with standard Census PCA tables (640,000 villages) and national MPLADS databases (MoSPI portal) to automatically populate new constituency deployments.\n\n• Webhook Adaptability: Dynamic keyboards and Gemini instructions allow the bot to auto-localize layout details for any district."
    p_r_body.font.size = Pt(14)
    p_r_body.font.color.rgb = TEXT_MUTED

    prs.save("presentation.pptx")
    print("PowerPoint presentation generated successfully as presentation.pptx")

if __name__ == "__main__":
    create_presentation()
