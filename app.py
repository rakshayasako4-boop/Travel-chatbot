import streamlit as st
import os
import requests
from groq import Groq
from dotenv import load_dotenv

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    HRFlowable
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

load_dotenv()

API_KEY = os.getenv("GROQ_API_KEY")
WEATHER_API_KEY = os.getenv("OPENWEATHER_API_KEY")

MODEL = "openai/gpt-oss-20b"

st.set_page_config(
    page_title="TripGenie AI",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="expanded"
)

client = Groq(api_key=API_KEY) if API_KEY else None


# ==========================================
# 2. SESSION STATE
# ==========================================

if "navigation" not in st.session_state:
    st.session_state.navigation = "Home"

if "selected_destination" not in st.session_state:
    st.session_state.selected_destination = ""

if "trip_destination" not in st.session_state:
    st.session_state.trip_destination = ""

if "messages" not in st.session_state:
    st.session_state.messages = []

if "weather_data" not in st.session_state:
    st.session_state.weather_data = None

if "generated_trip_plan" not in st.session_state:
    st.session_state.generated_trip_plan = None


if "navigate_to" in st.session_state:
    st.session_state.navigation = st.session_state.navigate_to
    del st.session_state.navigate_to


# ==========================================
# 3. AI RESPONSE FUNCTION
# ==========================================

def generate_ai_response(prompt, system_message=None):

    if client is None:
        return "Groq API key is missing. Please check your .env file."

    messages = []

    if system_message:
        messages.append({
            "role": "system",
            "content": system_message
        })

    messages.append({
        "role": "user",
        "content": prompt
    })

    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.7
    )

    return response.choices[0].message.content


# ==========================================
# 4. PDF GENERATOR FUNCTION
# ==========================================

def create_trip_pdf(destination, days, budget, people, interests, trip_plan):

    pdf_buffer = BytesIO()

    doc = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TripTitle",
        parent=styles["Title"],
        fontSize=24,
        textColor=colors.HexColor("#6C35A5"),
        alignment=TA_CENTER,
        spaceAfter=12
    )

    heading_style = ParagraphStyle(
        "TripHeading",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#6C35A5"),
        spaceBefore=10,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        "TripBody",
        parent=styles["BodyText"],
        fontSize=10,
        leading=16,
        spaceAfter=5
    )

    story = []

    story.append(Paragraph("TRIPGENIE AI", title_style))

    story.append(
        Paragraph(
            "Your Personalized Travel Itinerary",
            ParagraphStyle(
                "Subtitle",
                parent=styles["Normal"],
                alignment=TA_CENTER,
                textColor=colors.grey,
                fontSize=11
            )
        )
    )

    story.append(Spacer(1, 20))

    story.append(HRFlowable(
        width="100%",
        color=colors.HexColor("#9B59B6")
    ))

    story.append(Spacer(1, 15))

    story.append(Paragraph("TRIP DETAILS", heading_style))

    details = [
        f"<b>Destination:</b> {escape(str(destination))}",
        f"<b>Duration:</b> {days} Days",
        f"<b>Total Budget:</b> INR {budget:,}",
        f"<b>Number of Travellers:</b> {people}",
        f"<b>Interests:</b> {escape(', '.join(interests) if interests else 'General Tourism')}"
    ]

    for detail in details:
        story.append(Paragraph(detail, body_style))

    story.append(Spacer(1, 15))

    story.append(HRFlowable(
        width="100%",
        color=colors.lightgrey
    ))

    story.append(Paragraph("YOUR TRAVEL ITINERARY", heading_style))

    # Convert AI Markdown into readable PDF paragraphs

    for line in trip_plan.split("\n"):

        line = line.strip()

        if not line:
            story.append(Spacer(1, 5))
            continue

        if line.startswith("### "):
            story.append(
                Paragraph(
                    escape(line[4:]),
                    heading_style
                )
            )

        elif line.startswith("## "):
            story.append(
                Paragraph(
                    escape(line[3:]),
                    heading_style
                )
            )

        elif line.startswith("# "):
            story.append(
                Paragraph(
                    escape(line[2:]),
                    heading_style
                )
            )

        elif line.startswith(("- ", "* ")):
            story.append(
                Paragraph(
                    "&#8226; " + escape(line[2:]),
                    body_style
                )
            )

        else:
            # Remove Markdown bold and italic markers
            line = line.replace("**", "").replace("__", "")
            line = line.replace("*", "")

            story.append(
                Paragraph(
                    escape(line),
                    body_style
                )
            )

    story.append(Spacer(1, 20))

    story.append(HRFlowable(
        width="100%",
        color=colors.HexColor("#9B59B6")
    ))

    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            "Thank you for choosing TripGenie AI!",
            ParagraphStyle(
                "Footer",
                parent=styles["Normal"],
                alignment=TA_CENTER,
                textColor=colors.HexColor("#6C35A5"),
                fontSize=11
            )
        )
    )

    story.append(
        Paragraph(
            "Explore More | Travel Smarter | Discover Better",
            ParagraphStyle(
                "Footer2",
                parent=styles["Normal"],
                alignment=TA_CENTER,
                textColor=colors.grey,
                fontSize=9
            )
        )
    )

    doc.build(story)

    pdf_buffer.seek(0)

    return pdf_buffer.getvalue()


# ==========================================
# 5. OPENWEATHER API FUNCTION
# ==========================================

def get_weather(city):

    if not WEATHER_API_KEY:
        return {
            "error": "OpenWeather API key is missing. Check your .env file."
        }

    url = "https://api.openweathermap.org/data/2.5/weather"

    params = {
        "q": city,
        "appid": WEATHER_API_KEY,
        "units": "metric"
    }

    try:

        response = requests.get(
            url,
            params=params,
            timeout=10
        )

        if response.status_code == 200:

            data = response.json()

            return {
                "city": data.get("name", city),
                "country": data.get("sys", {}).get("country", ""),
                "temperature": data["main"]["temp"],
                "feels_like": data["main"]["feels_like"],
                "condition": data["weather"][0]["description"],
                "icon": data["weather"][0]["icon"],
                "humidity": data["main"]["humidity"],
                "wind": data["wind"]["speed"],
                "pressure": data["main"]["pressure"],
                "visibility": data.get("visibility")
            }

        elif response.status_code == 404:

            return {
                "error": "City not found. Please check the spelling."
            }

        elif response.status_code == 401:

            return {
                "error": "Invalid API key or API key not activated yet."
            }

        else:

            return {
                "error": response.json().get(
                    "message",
                    "Unable to fetch weather."
                )
            }

    except requests.Timeout:

        return {
            "error": "Weather request timed out. Try again."
        }

    except requests.RequestException as e:

        return {
            "error": f"Connection error: {e}"
        }


# ==========================================
# 6. CUSTOM CSS
# ==========================================

st.markdown("""
<style>

.stApp {
    background-color: #faf8ff;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 2rem;
}

.main-title {
    color: #6C35A5;
    font-size: 42px;
    font-weight: 800;
}

.subtitle {
    color: #777;
    font-size: 17px;
}

.hero {
    background: linear-gradient(120deg, #542080, #9B59B6);
    padding: 55px 35px;
    border-radius: 22px;
    color: white;
    margin-top: 20px;
    margin-bottom: 30px;
}

.hero h1 {
    font-size: 40px;
    color: white;
}

.hero p {
    font-size: 18px;
    color: white;
}

.stButton button {
    background-color: #7739b5;
    color: white;
    border-radius: 10px;
    border: none;
    width: 100%;
    font-weight: 600;
}

.stButton button:hover {
    background-color: #542080;
    color: white;
}

section[data-testid="stSidebar"] {
    background-color: #f0e7fa;
}

</style>
""", unsafe_allow_html=True)


# ==========================================
# 7. SIDEBAR NAVIGATION
# ==========================================

st.sidebar.markdown("# ✈️ TripGenie")

st.sidebar.caption("Your AI Travel Companion")

page = st.sidebar.radio(
    "NAVIGATION",
    [
        "Home",
        "Plan My Trip",
        "Live Weather",
        "AI Travel Assistant",
        "Explore Destinations",
        "Budget Planner"
    ],
    key="navigation"
)

st.sidebar.divider()

st.sidebar.markdown("### 🌍 Travel Smarter")

st.sidebar.write(
    "Discover beautiful places, create amazing journeys "
    "and explore the world with AI."
)


# ==========================================
# 8. HOME PAGE
# ==========================================

if page == "Home":

    st.markdown(
        '<div class="main-title">TripGenie ✈️</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="subtitle">Your AI-powered travel companion</div>',
        unsafe_allow_html=True
    )

    st.markdown("""
    <div class="hero">
        <h1>Discover Your Next Adventure 🌍</h1>
        <p>Explore amazing destinations and create your
        perfect journey with Artificial Intelligence.</p>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("✨ Explore Your Travel Experience")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown("### ✈️ Smart Trip Planning")
        st.write("Create personalized travel itineraries.")

    with col2:
        st.markdown("### 💰 Budget Friendly Trips")
        st.write("Plan your journey within your budget.")

    with col3:
        st.markdown("### 🌎 Discover Destinations")
        st.write("Explore beautiful places around the world.")

    st.divider()

    st.header("🔥 Popular Destinations")

    destinations = [
        {
            "name": "Ooty",
            "location": "Tamil Nadu, India",
            "image": "https://images.unsplash.com/photo-1597074866923-dc0589150358?w=600",
            "description": "Beautiful hill station and tea gardens."
        },
        {
            "name": "Goa",
            "location": "India",
            "image": "https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?w=600",
            "description": "Beaches, sunsets and adventures."
        },
        {
            "name": "Manali",
            "location": "Himachal Pradesh, India",
            "image": "https://images.unsplash.com/photo-1626621341517-bbf3d9990a23?w=600",
            "description": "Mountains, snow and beautiful nature."
        }
    ]

    cols = st.columns(3)

    for col, destination in zip(cols, destinations):

        with col:

            st.image(
                destination["image"],
                use_container_width=True
            )

            st.subheader(destination["name"])

            st.caption(destination["location"])

            st.write(destination["description"])

            if st.button(
                f"Plan Trip to {destination['name']}",
                key=f"trip_{destination['name']}"
            ):

                st.session_state.selected_destination = destination["name"]

                st.session_state.trip_destination = destination["name"]

                st.session_state.navigate_to = "Plan My Trip"

                st.rerun()

    st.divider()

    st.subheader("💜 Start Your Journey")

    if st.button("Plan My Dream Trip ✈️", key="home_plan"):

        st.session_state.navigate_to = "Plan My Trip"

        st.rerun()


# ==========================================
# 9. PLAN MY TRIP + PDF DOWNLOAD
# ==========================================

elif page == "Plan My Trip":

    st.header("🧳 Plan Your Dream Trip")

    st.write(
        "Tell us your preferences and let AI create your travel plan."
    )

    destination = st.text_input(
        "Where do you want to travel?",
        key="trip_destination",
        placeholder="Example: Ooty, Goa, Manali..."
    )

    col1, col2 = st.columns(2)

    with col1:

        days = st.number_input(
            "Number of Days",
            min_value=1,
            max_value=30,
            value=3
        )

        budget = st.number_input(
            "Total Budget (₹)",
            min_value=500,
            value=5000,
            step=500
        )

    with col2:

        people = st.number_input(
            "Number of Travellers",
            min_value=1,
            value=2
        )

        interests = st.multiselect(
            "Your Travel Interests",
            [
                "Nature",
                "Adventure",
                "Beaches",
                "Historical Places",
                "Shopping",
                "Food",
                "Photography"
            ]
        )

    if st.button("✨ Generate My Travel Plan"):

        if not destination.strip():

            st.warning("Please enter your destination.")

        elif client is None:

            st.error("Groq API key is missing. Check your .env file.")

        else:

            prompt = f"""
            Create a detailed travel itinerary.

            Destination: {destination}
            Duration: {days} days
            Total Budget: INR {budget}
            Number of Travellers: {people}
            Interests: {interests}

            Include:

            1. Day-wise travel itinerary.
            2. Famous tourist attractions.
            3. Food recommendations.
            4. Accommodation suggestions.
            5. Transportation suggestions.
            6. Estimated expenses.
            7. Travel tips.

            Keep the budget in mind.

            Clearly mention that prices are estimates
            and may change.
            """

            with st.spinner("Creating your dream trip..."):

                try:

                    result = generate_ai_response(prompt)

                    st.session_state.generated_trip_plan = {
                        "destination": destination,
                        "days": days,
                        "budget": budget,
                        "people": people,
                        "interests": interests,
                        "plan": result
                    }

                    st.success("Your Travel Plan is Ready! 🎉")

                except Exception as e:

                    st.error(f"AI Error: {e}")

    # Display generated itinerary

    saved_plan = st.session_state.generated_trip_plan

    if saved_plan:

        st.divider()

        st.subheader(
            f"✈️ Your Trip to {saved_plan['destination']}"
        )

        st.markdown(saved_plan["plan"])

        st.divider()

        st.subheader("📄 Download Your Travel Plan")

        st.write(
            "Download your personalized AI-generated travel itinerary "
            "as a PDF document."
        )

        try:

            pdf_file = create_trip_pdf(
                saved_plan["destination"],
                saved_plan["days"],
                saved_plan["budget"],
                saved_plan["people"],
                saved_plan["interests"],
                saved_plan["plan"]
            )

            filename = (
                saved_plan["destination"]
                .strip()
                .replace(" ", "_")
                + "_Trip_Itinerary.pdf"
            )

            st.download_button(
                label="📄 Download My Trip Plan",
                data=pdf_file,
                file_name=filename,
                mime="application/pdf",
                use_container_width=True
            )

            st.success("Your PDF is ready to download! 🎉")

        except Exception as e:

            st.error(f"PDF Generation Error: {e}")


# ==========================================
# 10. LIVE WEATHER
# ==========================================

elif page == "Live Weather":

    st.header("🌦️ Live Weather")

    st.write(
        "Check the current weather conditions for your travel destination."
    )

    default_city = st.session_state.get(
        "selected_destination",
        ""
    )

    city = st.text_input(
        "Enter a city or destination",
        value=default_city,
        placeholder="Example: Ooty, Madurai, Goa...",
        key="weather_city"
    )

    if st.button("🌤️ Check Weather", key="check_weather_button"):

        if not city.strip():

            st.warning("Please enter a destination.")

        else:

            with st.spinner(f"Getting weather for {city}..."):

                weather = get_weather(city.strip())

            if weather and "error" in weather:

                st.error(weather["error"])

            elif weather:

                st.session_state.weather_data = weather

    weather = st.session_state.weather_data

    if weather:

        location = weather["city"]

        if weather["country"]:
            location += f", {weather['country']}"

        st.divider()

        st.success(f"Current Weather in {location}")

        if weather["icon"]:

            icon_url = (
                "https://openweathermap.org/img/wn/"
                f"{weather['icon']}@2x.png"
            )

            st.image(icon_url, width=90)

        st.subheader(weather["condition"].title())

        col1, col2, col3 = st.columns(3)

        with col1:

            st.metric(
                "🌡️ Temperature",
                f"{weather['temperature']} °C"
            )

        with col2:

            st.metric(
                "🤗 Feels Like",
                f"{weather['feels_like']} °C"
            )

        with col3:

            st.metric(
                "💧 Humidity",
                f"{weather['humidity']}%"
            )

        col4, col5, col6 = st.columns(3)

        with col4:

            st.metric(
                "💨 Wind Speed",
                f"{weather['wind']} m/s"
            )

        with col5:

            st.metric(
                "🌡️ Pressure",
                f"{weather['pressure']} hPa"
            )

        with col6:

            visibility = weather["visibility"]

            if visibility is not None:
                visibility_km = visibility / 1000
                visibility_text = f"{visibility_km:.1f} km"
            else:
                visibility_text = "Not available"

            st.metric(
                "👁️ Visibility",
                visibility_text
            )

        st.divider()

        st.caption(
            "Weather information is provided by OpenWeather. "
            "Conditions can change, so check local forecasts before travelling."
        )

        st.subheader("🤖 AI Weather Travel Suggestions")

        if st.button("✨ Get Weather-Based Travel Tips"):

            if client is None:

                st.error("Groq API key is missing.")

            else:

                weather_prompt = f"""
                You are TripGenie, an AI travel assistant.

                Current weather information:

                Destination: {weather['city']}
                Temperature: {weather['temperature']} °C
                Condition: {weather['condition']}
                Humidity: {weather['humidity']}%
                Wind Speed: {weather['wind']} m/s

                Based on this weather:

                1. Give travel recommendations.
                2. Suggest suitable outdoor activities.
                3. Suggest indoor activities if needed.
                4. Recommend suitable clothing.
                5. Give useful travel precautions.

                Keep the answer friendly and organized.

                Use only the supplied weather information.
                """

                with st.spinner("Generating weather-based suggestions..."):

                    try:

                        suggestion = generate_ai_response(
                            weather_prompt
                        )

                        st.markdown(suggestion)

                    except Exception as e:

                        st.error(f"AI Error: {e}")


# ==========================================
# 11. AI TRAVEL ASSISTANT
# ==========================================

elif page == "AI Travel Assistant":

    st.header("💬 AI Travel Assistant")

    st.write(
        "Ask me anything about travel, technology, education and more!"
    )

    if client is None:

        st.error("Please configure your Groq API key in the .env file.")

    else:

        for message in st.session_state.messages:

            with st.chat_message(message["role"]):

                st.markdown(message["content"])

        prompt = st.chat_input("Ask TripGenie anything...")

        if prompt:

            st.session_state.messages.append({
                "role": "user",
                "content": prompt
            })

            with st.chat_message("user"):

                st.markdown(prompt)

            with st.chat_message("assistant"):

                with st.spinner("Thinking..."):

                    try:

                        response = client.chat.completions.create(
                            model=MODEL,
                            messages=[
                                {
                                    "role": "system",
                                    "content": """
                                    You are TripGenie, a helpful general AI
                                    and travel assistant.

                                    You can answer general questions,
                                    explain concepts, help with coding,
                                    provide travel recommendations,
                                    create itineraries and assist users.

                                    Give clear, accurate and friendly answers.

                                    Do not claim to have live information
                                    unless it has been verified.
                                    """
                                }
                            ] + st.session_state.messages,
                            temperature=0.7
                        )

                        answer = response.choices[0].message.content

                        st.markdown(answer)

                        st.session_state.messages.append({
                            "role": "assistant",
                            "content": answer
                        })

                    except Exception as e:

                        st.error(f"AI Error: {e}")


# ==========================================
# 12. EXPLORE DESTINATIONS
# ==========================================

elif page == "Explore Destinations":

    st.header("🌍 Explore Destinations")

    st.write(
        "Discover beautiful places based on your interests."
    )

    category = st.selectbox(
        "Choose your travel preference",
        [
            "Hill Stations",
            "Beaches",
            "Adventure",
            "Historical Places",
            "Nature",
            "Food and Culture"
        ]
    )

    if st.button("🔍 Explore Now"):

        if client is None:

            st.error("Please configure your Groq API key.")

        else:

            prompt = f"""
            Suggest 5 beautiful destinations in India
            for someone interested in {category}.

            For each destination explain:

            1. Location.
            2. Famous attractions.
            3. Activities.
            4. Best season to visit.
            5. Estimated travel tips.

            Present the answer in an organized format.
            """

            with st.spinner("Finding amazing destinations..."):

                try:

                    result = generate_ai_response(prompt)

                    st.success("Destinations Found! 🎉")

                    st.markdown(result)

                except Exception as e:

                    st.error(f"AI Error: {e}")


# ==========================================
# 13. BUDGET PLANNER
# ==========================================

elif page == "Budget Planner":

    st.header("💰 Smart Travel Budget Planner")

    st.write(
        "Calculate your estimated travel expenses."
    )

    col1, col2 = st.columns(2)

    with col1:

        transport = st.number_input(
            "Transportation Expenses (₹)",
            min_value=0,
            value=1000
        )

        hotel = st.number_input(
            "Accommodation Expenses (₹)",
            min_value=0,
            value=1500
        )

    with col2:

        food = st.number_input(
            "Food Expenses (₹)",
            min_value=0,
            value=1000
        )

        activities = st.number_input(
            "Activities and Shopping (₹)",
            min_value=0,
            value=500
        )

    total = transport + hotel + food + activities

    st.divider()

    st.subheader("📊 Your Travel Expenses")

    st.metric(
        "Total Estimated Budget",
        f"₹{total:,}"
    )

    st.write(f"🚗 Transportation: ₹{transport:,}")

    st.write(f"🏨 Accommodation: ₹{hotel:,}")

    st.write(f"🍔 Food: ₹{food:,}")

    st.write(f"🎡 Activities: ₹{activities:,}")

    st.success("Your budget calculation is complete!")


# ==========================================
# 14. FOOTER
# ==========================================

st.divider()

st.markdown(
    """
    <div style="text-align:center; color:#777;">
        ✈️ <b>TripGenie AI</b><br>
        Explore More | Travel Smarter | Discover Better ❤️
    </div>
    """,
    unsafe_allow_html=True
)