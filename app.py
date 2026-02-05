import streamlit as st
import os
import tempfile
from extractor import FujiSettingsExtractor
import pandas as pd

st.set_page_config(
    page_title="Fuji Custom Settings Extractor",
    page_icon="📷",
    layout="centered"
)

st.title("📷 Fujifilm Custom Settings Extractor")
st.markdown("""
Upload a Fujifilm JPEG to see the **Custom Settings** used to take the photo.
*(Requires ExifTool)*
""")

# Initialize Extractor
# In Cloud Version, we let the Extractor self-detect 'exiftool' from system path
extractor = FujiSettingsExtractor() 

uploaded_file = st.file_uploader("Drop your Fuji JPG here", type=["jpg", "jpeg"])

if uploaded_file is not None:
    # Save temp file
    with tempfile.NamedTemporaryFile(delete=False, suffix=".jpg") as tmp:
        tmp.write(uploaded_file.getbuffer())
        tmp_path = tmp.name

    with st.spinner("Extracting settings..."):
        data, debug = extractor.extract(tmp_path)
    
    # Cleanup temp file
    try:
        os.remove(tmp_path)
    except:
        pass

    if data:
        if "Error" in data:
            st.error(f"Error extracting data: {data['Error']}")
            st.warning("Make sure `exiftool.exe` is in the project folder or installed in your system PATH.")
        else:
            st.success("Analysis Complete!")
            
            # Display simple clean output
            st.text("Decoded:")
            
            # Format as requested: Key-Value JSON style but cleaner
            # Constructing a manual string to exactly match user's example style
            # {
            # "Key":"Value"
            # ...
            # }
            
            # Ensure order is preserved from extractor dict
            json_str = "{\n"
            for key, val in data.items():
                json_str += f'"{key}":"{val}"\n'
            json_str += "}"
            
            st.code(json_str, language="json")
    else:
        st.error("Could not extract metadata. Is the file a valid image?")
