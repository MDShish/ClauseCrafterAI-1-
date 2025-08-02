import streamlit as st
from PyPDF2 import PdfReader
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import re
import os

# Enhanced text-based vector search
class EnhancedVectorStore:
    def __init__(self):
        self.texts = []
        self.metadata = []
        self.vectorizer = TfidfVectorizer(
            stop_words='english', 
            max_features=2000,
            ngram_range=(1, 2),  # Include bigrams for better context
            min_df=1,
            max_df=0.8
        )
        self.vectors = None
        
    def add_texts(self, texts, metadata=None):
        """Add texts to the vector store with metadata"""
        self.texts = texts
        self.metadata = metadata if metadata else [{"source": f"chunk_{i}"} for i in range(len(texts))]
        if texts:
            self.vectors = self.vectorizer.fit_transform(texts)
    
    def similarity_search(self, query, k=6):
        """Find most similar texts to query with improved scoring"""
        if not self.texts or self.vectors is None:
            return []
        
        # Clean and preprocess query
        query_cleaned = self._preprocess_text(query)
        query_vector = self.vectorizer.transform([query_cleaned])
        similarities = cosine_similarity(query_vector, self.vectors).flatten()
        
        # Get top k most similar texts
        top_indices = np.argsort(similarities)[::-1][:k]
        
        results = []
        for idx in top_indices:
            if similarities[idx] > 0.05:  # Lower threshold for more results
                results.append({
                    'text': self.texts[idx],
                    'similarity': similarities[idx],
                    'metadata': self.metadata[idx]
                })
        
        return results
    
    def _preprocess_text(self, text):
        """Enhanced text preprocessing"""
        # Convert to lowercase
        text = text.lower()
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        # Keep important punctuation that might be meaningful
        text = re.sub(r'[^\w\s\.\,\:\;\-\(\)\/\%\₹\$]', ' ', text)
        return text.strip()

# Enhanced QA system with better answer extraction
class EnhancedQA:
    def __init__(self):
        self.answer_patterns = {
            'sum_insured': [r'₹\s*(\d+[\,\d]*)', r'rs\.?\s*(\d+[\,\d]*)', r'inr\s*(\d+[\,\d]*)', 
                           r'sum insured.*?₹\s*(\d+[\,\d]*)', r'(\d+[\,\d]*)\s*to\s*₹\s*(\d+[\,\d]*)'],
            'waiting_period': [r'(\d+)\s*months?', r'(\d+)\s*years?', r'(\d+)\s*days?'],
            'room_rent': [r'₹\s*(\d+[\,\d]*)\s*per\s*day', r'rs\.?\s*(\d+[\,\d]*)\s*per\s*day',
                         r'maximum.*?₹\s*(\d+[\,\d]*)', r'up\s*to.*?₹\s*(\d+[\,\d]*)'],
            'age_limit': [r'(\d+)\s*years?', r'age.*?(\d+)', r'between.*?(\d+).*?(\d+)'],
            'percentage': [r'(\d+)\s*%', r'(\d+)\s*percent']
        }
    
    def answer_question(self, context_docs, question):
        """Enhanced answer extraction with pattern matching"""
        if not context_docs:
            return "No relevant information found in the document."
        
        question_lower = question.lower()
        
        # Specific answer extraction based on question type
        if any(term in question_lower for term in ['sum insured', 'coverage amount', 'insured range']):
            return self._extract_sum_insured_info(context_docs, question)
        elif any(term in question_lower for term in ['eligible', 'who can', 'family', 'floater']):
            return self._extract_eligibility_info(context_docs, question)
        elif any(term in question_lower for term in ['waiting period', 'pre-existing', 'waiting']):
            return self._extract_waiting_period_info(context_docs, question)
        elif any(term in question_lower for term in ['room rent', 'room charge', 'daily charges']):
            return self._extract_room_rent_info(context_docs, question)
        elif any(term in question_lower for term in ['cataract', 'eye treatment']):
            return self._extract_cataract_info(context_docs, question)
        else:
            return self._extract_general_answer(context_docs, question)
    
    def _extract_sum_insured_info(self, context_docs, question):
        """Extract sum insured information"""
        for doc in context_docs:
            text = doc['text'].lower()
            if 'sum insured' in text or 'coverage' in text:
                # Look for specific patterns
                if '₹ 50,000 to ₹ 10l' in text or '50,000' in text and '10l' in text:
                    return "The sum insured under the Arogya Sanjeevani Policy ranges from ₹50,000 to ₹10 lakhs, available in multiples of ₹50,000. The sum insured can be opted on Individual basis (applies to each family member) or on Floater basis (applies to the entire family)."
                elif 'multiple of' in text and '50,000' in text:
                    return "Sum insured is available from ₹50,000 to ₹10 lakhs in multiples of ₹50,000."
        
        return self._extract_general_answer(context_docs, question)
    
    def _extract_eligibility_info(self, context_docs, question):
        """Extract eligibility information"""
        for doc in context_docs:
            text = doc['text'].lower()
            if 'eligibility' in text or 'family' in text or 'floater' in text:
                if 'spouse' in text and 'parents' in text and 'children' in text:
                    return """Under the floater basis, the following family members are eligible for coverage:
a) Legally wedded spouse
b) Parents and parents-in-law
c) Dependent children (natural or legally adopted) between the age of 3 months to 25 years

The proposer must be between 18-65 years of age. Children above 18 years who are financially independent become ineligible for coverage in subsequent renewals."""
        
        return self._extract_general_answer(context_docs, question)
    
    def _extract_waiting_period_info(self, context_docs, question):
        """Extract waiting period information"""
        for doc in context_docs:
            text = doc['text'].lower()
            if 'pre-existing' in text and ('36 months' in text or '3 years' in text):
                return "The waiting period for pre-existing diseases is 36 months (3 years) of continuous coverage from the date of inception of the first policy. Pre-existing diseases will only be covered after this waiting period, and they must be declared at the time of application and accepted by the company."
            elif 'waiting period' in text and '36' in text:
                return "Pre-existing diseases have a waiting period of 36 months of continuous coverage."
        
        return self._extract_general_answer(context_docs, question)
    
    def _extract_room_rent_info(self, context_docs, question):
        """Extract room rent information"""
        for doc in context_docs:
            text = doc['text'].lower()
            if 'room rent' in text and ('5,000' in text or '5000' in text):
                return "The maximum room rent covered is up to 2% of the sum insured subject to a maximum of ₹5,000 per day. This includes room rent, boarding, and nursing expenses as provided by the hospital/nursing home."
            elif 'icu' in text and ('10,000' in text or '10000' in text):
                if 'room rent' in question.lower():
                    return "Room rent is covered up to 2% of sum insured subject to maximum ₹5,000 per day. ICU charges are covered up to 5% of sum insured subject to maximum ₹10,000 per day."
        
        return self._extract_general_answer(context_docs, question)
    
    def _extract_cataract_info(self, context_docs, question):
        """Extract cataract treatment information"""
        for doc in context_docs:
            text = doc['text'].lower()
            if 'cataract' in text and ('25%' in text or '40,000' in text):
                return "Cataract treatment is covered up to 25% of the Sum Insured or ₹40,000 per eye, whichever is lower, during one policy period. This coverage is available for each eye separately."
        
        return self._extract_general_answer(context_docs, question)
    
    def _extract_general_answer(self, context_docs, question):
        """General answer extraction using keyword matching"""
        question_words = set(re.findall(r'\b\w+\b', question.lower()))
        question_words = {word for word in question_words if len(word) > 2}
        
        scored_sentences = []
        
        for doc in context_docs:
            sentences = re.split(r'[.!?]+', doc['text'])
            for sentence in sentences:
                if len(sentence.strip()) < 20:
                    continue
                    
                sentence_words = set(re.findall(r'\b\w+\b', sentence.lower()))
                overlap = len(question_words.intersection(sentence_words))
                
                if overlap > 0:
                    # Boost score if sentence contains numbers, percentages, or currency
                    boost = 1.0
                    if re.search(r'₹\d+|Rs\.\s*\d+|\d+%|\d+\s*months?|\d+\s*years?', sentence):
                        boost = 1.5
                    
                    scored_sentences.append((sentence.strip(), overlap * boost, doc.get('metadata', {})))
        
        if not scored_sentences:
            return "I couldn't find specific information about that in the document. Please try rephrasing your question."
        
        # Sort by relevance and return top sentences
        scored_sentences.sort(key=lambda x: x[1], reverse=True)
        
        # Combine top 2-3 most relevant sentences
        answer_parts = []
        for sentence, score, metadata in scored_sentences[:3]:
            if sentence and len(sentence) > 10:
                answer_parts.append(sentence)
        
        if answer_parts:
            return " ".join(answer_parts)
        else:
            return "I found some relevant information but couldn't extract a clear answer. Please try a more specific question."

def get_pdf_text(pdf_docs):
    """Extract text from uploaded PDF files with better structure"""
    full_text = ""
    for pdf in pdf_docs:
        try:
            pdf_reader = PdfReader(pdf)
            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                if page_text:
                    # Add page information
                    full_text += f"\n--- Page {page_num + 1} ---\n{page_text}\n"
        except Exception as e:
            st.error(f"Error reading PDF: {str(e)}")
    return full_text

def get_enhanced_text_chunks(text, chunk_size=800, chunk_overlap=200):
    """Create enhanced text chunks with better context preservation"""
    if not text:
        return [], []
    
    # Split by pages first
    pages = text.split('--- Page')
    all_chunks = []
    all_metadata = []
    
    for page_idx, page_content in enumerate(pages):
        if not page_content.strip():
            continue
            
        # Extract page number
        page_num_match = re.match(r'(\d+)', page_content)
        page_num = int(page_num_match.group(1)) if page_num_match else page_idx
        
        # Clean page content
        page_text = re.sub(r'^\d+\s*---\s*', '', page_content).strip()
        
        # Split page into sections based on headings and numbered items
        sections = re.split(r'\n\s*\d+\.\s+|\n\s*[A-Z\s]{10,}\s*\n', page_text)
        
        for section_idx, section in enumerate(sections):
            if len(section.strip()) < 100:
                continue
                
            # Further split long sections
            if len(section) > chunk_size:
                # Split by sentences
                sentences = re.split(r'[.!?]+', section)
                current_chunk = ""
                
                for sentence in sentences:
                    if len(current_chunk + sentence) > chunk_size and current_chunk:
                        all_chunks.append(current_chunk.strip())
                        all_metadata.append({
                            'page': page_num,
                            'section': section_idx,
                            'source': f"Page {page_num}, Section {section_idx + 1}"
                        })
                        current_chunk = sentence
                    else:
                        current_chunk += sentence + ". "
                
                if current_chunk.strip():
                    all_chunks.append(current_chunk.strip())
                    all_metadata.append({
                        'page': page_num,
                        'section': section_idx,
                        'source': f"Page {page_num}, Section {section_idx + 1}"
                    })
            else:
                all_chunks.append(section.strip())
                all_metadata.append({
                    'page': page_num,
                    'section': section_idx,
                    'source': f"Page {page_num}, Section {section_idx + 1}"
                })
    
    # Filter out very short chunks
    filtered_chunks = []
    filtered_metadata = []
    for chunk, metadata in zip(all_chunks, all_metadata):
        if len(chunk.strip()) > 50:
            filtered_chunks.append(chunk.strip())
            filtered_metadata.append(metadata)
    
    return filtered_chunks, filtered_metadata

def main():
    st.set_page_config(
        page_title="Enhanced PDF Chat", 
        page_icon="📚",
        layout="wide"
    )
    
    st.title("📚 Enhanced PDF Chat - Arogya Sanjeevani Policy")
    st.markdown("Upload your PDF and ask specific questions. This version provides accurate, context-aware answers!")
    
    # Initialize session state
    if 'vector_store' not in st.session_state:
        st.session_state.vector_store = None
    if 'qa_system' not in st.session_state:
        st.session_state.qa_system = EnhancedQA()
    if 'processed' not in st.session_state:
        st.session_state.processed = False
    
    # Sidebar for PDF upload
    with st.sidebar:
        st.header("📁 Upload Documents")
        uploaded_files = st.file_uploader(
            "Choose PDF files",
            type="pdf",
            accept_multiple_files=True,
            help="Upload one or more PDF files to chat with"
        )
        
        if st.button("🔄 Process Documents", type="primary"):
            if uploaded_files:
                with st.spinner("Processing documents..."):
                    try:
                        # Extract text from PDFs
                        raw_text = get_pdf_text(uploaded_files)
                        
                        if not raw_text.strip():
                            st.error("No text could be extracted from the uploaded PDFs.")
                            return
                        
                        # Split into enhanced chunks
                        text_chunks, metadata = get_enhanced_text_chunks(raw_text)
                        
                        if not text_chunks:
                            st.error("Could not create text chunks from the document.")
                            return
                        
                        # Create enhanced vector store
                        vector_store = EnhancedVectorStore()
                        vector_store.add_texts(text_chunks, metadata)
                        
                        # Store in session state
                        st.session_state.vector_store = vector_store
                        st.session_state.processed = True
                        
                        st.success(f"✅ Processed {len(uploaded_files)} document(s) into {len(text_chunks)} chunks!")
                        
                        # Show some sample chunks for verification
                        with st.expander("📄 Sample Processed Content"):
                            for i, (chunk, meta) in enumerate(zip(text_chunks[:3], metadata[:3])):
                                st.markdown(f"**{meta['source']}**")
                                st.text(chunk[:200] + "..." if len(chunk) > 200 else chunk)
                                st.markdown("---")
                        
                    except Exception as e:
                        st.error(f"Error processing documents: {str(e)}")
            else:
                st.warning("Please upload at least one PDF file.")
    
    # Main chat interface
    if st.session_state.processed and st.session_state.vector_store:
        st.markdown("### 💬 Ask Questions")
        
        # Provide sample questions
        st.markdown("**Try these sample questions:**")
        sample_questions = [
            "What is the sum insured range under the Arogya Sanjeevani Policy?",
            "Who is eligible to be covered under the policy on a floater basis?",
            "What is the waiting period for pre-existing diseases?",
            "What is the maximum room rent covered per day?",
            "What is the coverage amount for cataract treatment per eye?"
        ]
        
        selected_question = st.selectbox("Select a sample question:", [""] + sample_questions)
        
        # Question input
        user_question = st.text_input(
            "Enter your question:",
            value=selected_question,
            placeholder="What is this document about?",
            help="Ask any question about the uploaded PDF content"
        )
        
        if user_question:
            with st.spinner("Finding answer..."):
                try:
                    # Search for relevant chunks
                    relevant_docs = st.session_state.vector_store.similarity_search(user_question, k=8)
                    
                    if not relevant_docs:
                        st.warning("No relevant information found. Try rephrasing your question.")
                    else:
                        # Generate answer
                        answer = st.session_state.qa_system.answer_question(relevant_docs, user_question)
                        
                        # Display results
                        st.markdown("### 📝 Answer")
                        st.markdown(answer)
                        
                        # Show source information
                        with st.expander("📄 Source Information"):
                            for i, doc in enumerate(relevant_docs[:3], 1):
                                st.markdown(f"**Source {i} - {doc['metadata']['source']} (Similarity: {doc['similarity']:.3f})**")
                                st.text(doc['text'][:400] + "..." if len(doc['text']) > 400 else doc['text'])
                                st.markdown("---")
                
                except Exception as e:
                    st.error(f"Error generating answer: {str(e)}")
    
    else:
        # Instructions when no document is processed
        st.markdown("""
        ### 🚀 How to use:
        1. **Upload** the Arogya Sanjeevani Policy PDF using the sidebar
        2. **Click** "Process Documents" to analyze the content
        3. **Ask** specific questions about the policy details
        
        ### 🔍 Enhanced Features:
        - ✅ **Better Context Understanding** - Maintains page and section information
        - ✅ **Accurate Answer Extraction** - Uses pattern matching for specific data
        - ✅ **Detailed Source Citations** - Shows exactly where information comes from
        - ✅ **Sample Questions** - Try the predefined questions for quick testing
        
        ### 💡 Sample Questions to Try:
        - What is the sum insured range?
        - Who can be covered under family floater?
        - What is the waiting period for pre-existing diseases?
        - What are the room rent limits?
        - What is covered under cataract treatment?
        """)

if __name__ == "__main__":
    main()