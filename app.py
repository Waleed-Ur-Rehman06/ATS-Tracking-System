from dotenv import load_dotenv
import os
import io
import base64
from PIL import Image
import pdf2image
import google.generativeai as genai
from flask import Flask, render_template, request, jsonify

# Load environment variables from .env file
load_dotenv()

# Configure Google Generative AI
genai.configure(api_key=os.getenv("GOOGLE_API_KEY"))

# Initialize Flask app
app = Flask(__name__)

# --- Gemini API Functions ---

def get_gemini_response(input_text, pdf_content, prompt):
    """
    Interacts with the gemini-2.5-flash model to get a response.
    input_text: Job description from the user.
    pdf_content: Processed PDF content (image data).
    prompt: The specific prompt for the Gemini model.
    """
    # Use 'gemini-2.5-flash' for multimodal input (text + image)
    model = genai.GenerativeModel('gemini-2.5-flash')
    response = model.generate_content([input_text, pdf_content[0], prompt])
    return response.text

def input_pdf_setup(uploaded_file_stream):
    """
    Converts the first page of a PDF file stream into a base64 encoded JPEG image.
    uploaded_file_stream: A file-like object (e.g., from request.files['file']).
    """
    if uploaded_file_stream is not None:
        try:
            
            images = pdf2image.convert_from_bytes(uploaded_file_stream.read())

            if not images:
                raise ValueError("Could not convert PDF to image. PDF might be empty or corrupted.")

            first_page = images[0]

            # Convert to bytes
            img_byte_arr = io.BytesIO()
            first_page.save(img_byte_arr, format='JPEG')
            img_byte_arr = img_byte_arr.getvalue()

            pdf_parts = [
                {
                    "mime_type": "image/jpeg",
                    "data": base64.b64encode(img_byte_arr).decode()  # encode to base64
                }
            ]
            return pdf_parts
        except Exception as e:
            print(f"Error processing PDF: {e}")
            raise RuntimeError(f"Failed to process PDF: {e}")
    else:
        raise FileNotFoundError("No file uploaded or file stream is empty.")

# --- Flask Routes ---

@app.route('/')
def index():
    """
    Renders the main index page of the application.
    """
    return render_template('index.html')

@app.route('/analyze_resume', methods=['POST'])
def analyze_resume():
    """
    Handles the AJAX POST request for resume analysis.
    """
    if 'resume' not in request.files:
        return jsonify({"error": "No resume file provided"}), 400
    if 'job_description' not in request.form:
        return jsonify({"error": "No job description provided"}), 400
    if 'analysis_type' not in request.form:
        return jsonify({"error": "No analysis type specified"}), 400

    uploaded_file = request.files['resume']
    job_description = request.form['job_description']
    analysis_type = request.form['analysis_type']

    if uploaded_file.filename == '':
        return jsonify({"error": "No selected file"}), 400

    if uploaded_file and job_description:
        try:
            pdf_content = input_pdf_setup(uploaded_file.stream) # Pass the stream directly

            # Define prompts based on analysis type
            if analysis_type == 'about_resume':
                input_prompt = """
                You are an experienced Technical Human Resource Manager, your task is to review the provided resume against the job description.
                Please share your professional evaluation on whether the candidate's profile aligns with the role.
                Highlight the strengths and weaknesses of the applicant in relation to the specified job requirements.
                """
            elif analysis_type == 'percentage_match':
                input_prompt = """
                You are an skilled ATS (Applicant Tracking System) scanner with a deep understanding of data science and ATS functionality,
                your task is to evaluate the resume against the provided job description. give me the percentage of match if the resume matches
                the job description. First the output should come as percentage and then keywords missing and last final thoughts.
                """
            else:
                return jsonify({"error": "Invalid analysis type"}), 400

            response_text = get_gemini_response(job_description, pdf_content, input_prompt)
            return jsonify({"success": True, "response": response_text})

        except FileNotFoundError as e:
            return jsonify({"error": str(e)}), 400
        except RuntimeError as e:
            return jsonify({"error": str(e)}), 500 # Handle PDF processing errors
        except Exception as e:
            return jsonify({"error": f"An unexpected error occurred: {e}"}), 500
    else:
        return jsonify({"error": "Please provide both job description and resume."}), 400

# Run the Flask app
if __name__ == '__main__':
    # Debug mode is great for development, but set to False in production
    app.run(debug=True, host='0.0.0.0', port=5000)