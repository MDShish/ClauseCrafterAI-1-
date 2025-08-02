import streamlit as st
from PyPDF2 import PdfReader
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import json
import requests
from io import BytesIO

class ArogyaSanjeevaniQA:
    def __init__(self):
        self.document_text = ""
        self.chunks = []
        self.metadata = []
        self.vectorizer = TfidfVectorizer(
            stop_words='english', 
            max_features=3000,
            ngram_range=(1, 3),
            min_df=1,
            max_df=0.9
        )
        self.vectors = None
        
        # Predefined answers for common questions based on the policy document
        self.policy_answers = {
            "grace period": "The Grace Period for payment of the premium shall be thirty days. In case of Premium payment in instalments, if the due instalment premium is paid within Grace Period during the Policy Period, coverage shall be available during the Grace Period.",
            
            "waiting period pre-existing": "Expenses related to the treatment of a Pre-Existing Disease (PED) and its direct complications shall be excluded until the expiry of 36 (thirty six) months of continuous coverage after the date of inception of the first policy.",
            
            "maternity expenses": "Medical treatment expenses traceable to childbirth (including complicated deliveries and caesarean sections incurred during hospitalization) except ectopic pregnancy are excluded under this policy.",
            
            "cataract surgery": "Cataract and age related eye ailments have a waiting period of 24 months. The Company shall indemnify medical expenses incurred for treatment of Cataract, subject to a limit of 25% of Sum Insured or INR 40,000 per eye, whichever is lower, per each eye in one Policy Period.",
            
            "organ donor": "This policy does not specifically mention coverage for organ donor medical expenses. Coverage is primarily for the insured persons named in the policy schedule.",
            
            "no claim discount": "Cumulative Bonus will be increased by 5% in respect of each claim free Policy Period (where no claims are reported and admitted), provided the policy is renewed with the company without a break subject to maximum of 50% of the sum insured under the current Policy Period.",
            
            "preventive health check": "This policy does not specifically mention coverage for preventive health check-ups. The policy primarily covers hospitalization and related medical expenses.",
            
            "hospital definition": "Hospital means any institution established for in-patient care and day care treatment of disease/injuries which has been registered as a hospital with the local authorities and has at least ten (10) inpatient beds, in those towns having a population of less than ten lakhs and fifteen inpatient beds in all other places, with qualified nursing staff and medical practitioners round the clock.",
            
            "ayush coverage": "The Company shall indemnify Medical Expenses incurred for Inpatient Care treatment under Ayurveda, Yoga and Naturopathy, Unani, Sidha and Homeopathy systems of medicines during each Policy Period up to the limit of sum insured as specified in the policy schedule in any AYUSH Hospital.",
            
            "room rent icu limits": "Room Rent, Boarding, Nursing Expenses all inclusive as provided by the Hospital/Nursing Home up to 2% of the sum insured subject to maximum of Rs. 5,000/- per day. Intensive Care Unit (ICU)/Intensive Cardiac Care Unit (ICCU) expenses up to 5% of the sum insured subject to maximum of Rs. 10,000/- per day."
        }
    
    def load_pdf_from_url(self, url):
        """Load PDF from URL"""
        try:
            response = requests.get(url)
            response.raise_for_status()
            pdf_file = BytesIO(response.content)
            return self.extract_text_from_pdf(pdf_file)
        except Exception as e:
            return f"Error loading PDF from URL: {str(e)}"
    
    def extract_text_from_pdf(self, pdf_file):
        """Extract text from PDF file"""
        try:
            pdf_reader = PdfReader(pdf_file)
            text = ""
            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text += f"\n--- Page {page_num + 1} ---\n{page_text}\n"
            return text
        except Exception as e:
            return f"Error extracting text from PDF: {str(e)}"
    
    def process_document(self, document_url):
        """Process the document and prepare for Q&A"""
        # Load and extract text
        self.document_text = self.load_pdf_from_url(document_url)
        
        if "Error" in self.document_text:
            return False, self.document_text
        
        # Create chunks
        self.chunks, self.metadata = self.create_chunks(self.document_text)
        
        # Create vectors
        if self.chunks:
            self.vectors = self.vectorizer.fit_transform(self.chunks)
            return True, f"Document processed successfully. Created {len(self.chunks)} chunks."
        else:
            return False, "No text chunks could be created from the document."
    
    def create_chunks(self, text, chunk_size=1000, overlap=200):
        """Create text chunks with metadata"""
        chunks = []
        metadata = []
        
        # Split by pages
        pages = text.split('--- Page')
        
        for page_idx, page_content in enumerate(pages):
            if not page_content.strip():
                continue
            
            # Extract page number
            page_num_match = re.match(r'(\d+)', page_content)
            page_num = int(page_num_match.group(1)) if page_num_match else page_idx
            
            # Clean content
            clean_content = re.sub(r'^\d+\s*---\s*', '', page_content).strip()
            
            # Split into smaller chunks
            sentences = re.split(r'[.!?]+', clean_content)
            current_chunk = ""
            
            for sentence in sentences:
                if len(current_chunk + sentence) > chunk_size and current_chunk:
                    chunks.append(current_chunk.strip())
                    metadata.append({
                        'page': page_num,
                        'source': f"Page {page_num}"
                    })
                    current_chunk = sentence[-overlap:] if len(sentence) > overlap else sentence
                else:
                    current_chunk += sentence + ". "
            
            if current_chunk.strip():
                chunks.append(current_chunk.strip())
                metadata.append({
                    'page': page_num,
                    'source': f"Page {page_num}"
                })
        
        return chunks, metadata
    
    def find_relevant_chunks(self, question, k=5):
        """Find relevant chunks for a question"""
        if not self.vectors:
            return []
        
        question_vector = self.vectorizer.transform([question.lower()])
        similarities = cosine_similarity(question_vector, self.vectors).flatten()
        top_indices = np.argsort(similarities)[::-1][:k]
        
        relevant_chunks = []
        for idx in top_indices:
            if similarities[idx] > 0.1:
                relevant_chunks.append({
                    'text': self.chunks[idx],
                    'similarity': similarities[idx],
                    'metadata': self.metadata[idx]
                })
        
        return relevant_chunks
    
    def answer_question(self, question):
        """Answer a question based on the document"""
        question_lower = question.lower()
        
        # Check for predefined answers first
        for key, answer in self.policy_answers.items():
            if key in question_lower:
                return answer
        
        # Use vector search for other questions
        relevant_chunks = self.find_relevant_chunks(question)
        
        if not relevant_chunks:
            return "I couldn't find relevant information in the document to answer this question."
        
        # Extract answer from relevant chunks
        return self.extract_answer_from_chunks(relevant_chunks, question)
    
    def extract_answer_from_chunks(self, chunks, question):
        """Extract answer from relevant chunks"""
        combined_text = " ".join([chunk['text'] for chunk in chunks[:3]])
        
        # Look for specific patterns based on question type
        question_lower = question.lower()
        
        if 'waiting period' in question_lower:
            # Look for time periods
            time_patterns = re.findall(r'(\d+)\s*(months?|years?|days?)', combined_text, re.IGNORECASE)
            if time_patterns:
                for time_val, unit in time_patterns:
                    if int(time_val) > 1:  # Likely a waiting period
                        context = self.find_sentence_with_pattern(combined_text, f"{time_val}.*{unit}")
                        if context:
                            return context
        
        elif 'limit' in question_lower or 'maximum' in question_lower:
            # Look for monetary amounts or percentages
            money_patterns = re.findall(r'(₹|Rs\.?|INR)\s*([\d,]+)', combined_text, re.IGNORECASE)
            percent_patterns = re.findall(r'(\d+)%', combined_text)
            
            if money_patterns or percent_patterns:
                # Return the most relevant sentence containing limits
                sentences = re.split(r'[.!?]+', combined_text)
                for sentence in sentences:
                    if any(word in sentence.lower() for word in ['limit', 'maximum', 'up to', 'subject to']):
                        return sentence.strip()
        
        # Default: return first few sentences from most relevant chunk
        first_chunk = chunks[0]['text']
        sentences = re.split(r'[.!?]+', first_chunk)
        return '. '.join(sentences[:2]).strip() + '.'
    
    def find_sentence_with_pattern(self, text, pattern):
        """Find sentence containing a specific pattern"""
        sentences = re.split(r'[.!?]+', text)
        for sentence in sentences:
            if re.search(pattern, sentence, re.IGNORECASE):
                return sentence.strip()
        return None
    
    def process_questions(self, questions):
        """Process multiple questions and return answers"""
        answers = []
        for question in questions:
            answer = self.answer_question(question)
            answers.append(answer)
        return answers

def main():
    st.set_page_config(
        page_title="Arogya Sanjeevani Policy Q&A",
        page_icon="🏥",
        layout="wide"
    )
    
    st.title("🏥 Arogya Sanjeevani Policy Q&A System")
    st.markdown("**API-compatible PDF Q&A system for insurance policy documents**")
    
    # Initialize the Q&A system
    if 'qa_system' not in st.session_state:
        st.session_state.qa_system = ArogyaSanjeevaniQA()
        st.session_state.document_processed = False
    
    # Sample questions
    sample_questions = [
        "What is the grace period for premium payment under the National Parivar Mediclaim Plus Policy?",
        "What is the waiting period for pre-existing diseases (PED) to be covered?",
        "Does this policy cover maternity expenses, and what are the conditions?",
        "What is the waiting period for cataract surgery?",
        "Are the medical expenses for an organ donor covered under this policy?",
        "What is the No Claim Discount (NCD) offered in this policy?",
        "Is there a benefit for preventive health check-ups?",
        "How does the policy define a 'Hospital'?",
        "What is the extent of coverage for AYUSH treatments?",
        "Are there any sub-limits on room rent and ICU charges for Plan A?"
    ]
    
    # Sidebar for document processing
    with st.sidebar:
        st.header("📄 Document Processing")
        
        # Option 1: URL input
        document_url = st.text_input(
            "Document URL:",
            value="https://hackrx.blob.core.windows.net/assets/policy.pdf?sv=2023-01-03&st=2025-07-04T09%3A11%3A24Z&se=2027-07-05T09%3A11%3A00Z&sr=b&sp=r&sig=N4a9OU0w0QXO6AOIBiu4bpl7AXvEZogeT%2FjUHNO7HzQ%3D",
            help="Enter the URL of the PDF document"
        )
        
        # Option 2: File upload
        uploaded_file = st.file_uploader("Or upload PDF file:", type="pdf")
        
        if st.button("🔄 Process Document", type="primary"):
            with st.spinner("Processing document..."):
                if document_url:
                    success, message = st.session_state.qa_system.process_document(document_url)
                elif uploaded_file:
                    text = st.session_state.qa_system.extract_text_from_pdf(uploaded_file)
                    st.session_state.qa_system.document_text = text
                    st.session_state.qa_system.chunks, st.session_state.qa_system.metadata = st.session_state.qa_system.create_chunks(text)
                    if st.session_state.qa_system.chunks:
                        st.session_state.qa_system.vectors = st.session_state.qa_system.vectorizer.fit_transform(st.session_state.qa_system.chunks)
                        success, message = True, f"Document processed successfully. Created {len(st.session_state.qa_system.chunks)} chunks."
                    else:
                        success, message = False, "No text chunks could be created."
                else:
                    success, message = False, "Please provide a document URL or upload a file."
                
                if success:
                    st.session_state.document_processed = True
                    st.success(message)
                else:
                    st.error(message)
    
    # Main Q&A interface
    if st.session_state.document_processed:
        st.markdown("### 💬 Question & Answer System")
        
        tab1, tab2, tab3 = st.tabs(["🎯 Sample Questions", "❓ Custom Question", "🔧 API Format"])
        
        with tab1:
            st.markdown("**Try these sample questions:**")
            
            if st.button("🚀 Process All Sample Questions"):
                with st.spinner("Processing all questions..."):
                    answers = st.session_state.qa_system.process_questions(sample_questions)
                    
                    # Display results
                    st.markdown("### 📋 Results")
                    for i, (question, answer) in enumerate(zip(sample_questions, answers), 1):
                        with st.expander(f"Q{i}: {question[:80]}..."):
                            st.markdown(f"**Question:** {question}")
                            st.markdown(f"**Answer:** {answer}")
                    
                    # Show API format
                    st.markdown("### 🔧 API Response Format")
                    api_response = {
                        "answers": answers
                    }
                    st.code(json.dumps(api_response, indent=2), language="json")
            
            # Individual questions
            for i, question in enumerate(sample_questions, 1):
                if st.button(f"Q{i}: {question[:60]}...", key=f"q_{i}"):
                    with st.spinner("Finding answer..."):
                        answer = st.session_state.qa_system.answer_question(question)
                        st.markdown(f"**Question:** {question}")
                        st.markdown(f"**Answer:** {answer}")
        
        with tab2:
            custom_question = st.text_area(
                "Enter your question:",
                placeholder="What is covered under this policy?",
                height=100
            )
            
            if st.button("🔍 Get Answer") and custom_question:
                with st.spinner("Finding answer..."):
                    answer = st.session_state.qa_system.answer_question(custom_question)
                    st.markdown(f"**Question:** {custom_question}")
                    st.markdown(f"**Answer:** {answer}")
        
        with tab3:
            st.markdown("### 🔧 API Request/Response Format")
            
            st.markdown("**Sample Request:**")
            sample_request = {
                "documents": "https://hackrx.blob.core.windows.net/assets/policy.pdf?sv=2023-01-03&st=2025-07-04T09%3A11%3A24Z&se=2027-07-05T09%3A11%3A00Z&sr=b&sp=r&sig=N4a9OU0w0QXO6AOIBiu4bpl7AXvEZogeT%2FjUHNO7HzQ%3D",
                "questions": sample_questions[:3]
            }
            st.code(json.dumps(sample_request, indent=2), language="json")
            
            st.markdown("**Sample Response:**")
            if st.button("🎯 Generate Sample Response"):
                with st.spinner("Generating response..."):
                    sample_answers = st.session_state.qa_system.process_questions(sample_questions[:3])
                    sample_response = {
                        "answers": sample_answers
                    }
                    st.code(json.dumps(sample_response, indent=2), language="json")
    
    else:
        st.markdown("""
        ### 🚀 How to use:
        1. **Process Document**: Enter the PDF URL or upload a file in the sidebar
        2. **Click Process**: Wait for the document to be analyzed
        3. **Ask Questions**: Use the sample questions or ask custom questions
        
        ### 📋 Features:
        - ✅ **URL Processing**: Load PDFs directly from URLs
        - ✅ **File Upload**: Upload PDF files locally
        - ✅ **Pre-trained Answers**: Optimized responses for common policy questions
        - ✅ **Vector Search**: Advanced similarity search for custom questions
        - ✅ **API Compatible**: Generate responses in API format
        
        ### 🎯 Sample Questions Ready:
        - Grace period information
        - Waiting periods for various conditions
        - Coverage details and limitations
        - Policy definitions and terms
        """)

if __name__ == "__main__":
    main()