import exiftool
import os
import re
import shutil

class FujiSettingsExtractor:
    def __init__(self, exiftool_path=None):
        # Dynamic Detection for Cloud (Linux) vs Local (Windows)
        if exiftool_path is None:
            # Check system path first (works for Cloud/Linux with packages.txt)
            system_exif = shutil.which("exiftool")
            if system_exif:
                self.exiftool_path = system_exif
            else:
                # Fallback to local windows file for testing
                local_exif = os.path.join(os.getcwd(), "exiftool.exe")
                if os.path.exists(local_exif):
                    self.exiftool_path = local_exif
                else:
                    self.exiftool_path = "exiftool" # Last resort default
        else:
             self.exiftool_path = exiftool_path

    def _clean_int(self, val):
        """
        Robustly extracts an integer from a string, supporting "+123", "  123 ", "Value: 123", etc.
        Returns the integer or None if failed.
        """
        try:
            # Try direct int conversion first (handles "+8", "-1", "8")
            return int(val)
        except (ValueError, TypeError):
            # Try regex
            match = re.search(r'([-+]?\d+)', str(val))
            if match:
                try:
                    return int(match.group(1))
                except:
                    pass
            return None

    def _decode_value(self, tag, value, extra_data=None):
        """
        Decodes raw Fuji values to human readable strings based on strict field test rules.
        Returns tuple: (DecodedString, RawValue)
        """
        raw_str = str(value)
        if value is None:
            return "N/A", "N/A"
        
        # --- LOOKUP TABLES ---
        FILM_SIM_MAP = {
            1536: "Classic Chrome",
            2048: "Classic Neg.",
            0: "Standard (Provia)",
            256: "Standard (Provia)", 
            288: "Astia (Soft)",
            512: "Velvia",
            1024: "Astia",
            1280: "Pro Neg. Std",
            1281: "Pro Neg. Hi",
            1792: "Eterna",
            2049: "Acros",
            2304: "Bleach Bypass",
        }

        WB_MAP = {
            256: "Daylight (日光)",
            512: "Cloudy (陰天)",
            768: "Daylight Fluorescent",
            1024: "Warm White Fluorescent",
            1280: "Cool White Fluorescent",
            1536: "Incandescent",
            61: "Underwater", # Wait, 3840 is underwater usually? Keeping original map
            3840: "Underwater",
            4080: "Kelvin (自訂色溫)",
            0: "Auto"
        }

        CHROME_FX_MAP = {
            64: "Strong (強)",
            32: "Weak (弱)",
            0: "Off (關)"
        }

        # Updated Sharpness Map (Final Fix)
        SHARPNESS_MAP = {
            # --- Negative Values ---
            1: "-3",  
            2: "-2",
            130: "-1",

            # --- Zero ---
            3: "0",

            # --- Positive Values ---
            132: "+1",
            4: "+2",
            5: "+3",
            6: "+4",

            # --- Extreme / Edge Cases ---
            0: "-4",       
            128: "-4",     
            134: "+2",     
        }
        
        # Updated NR Map (Final Debug)
        NR_MAP = {
            # --- Observed IDs ---
            640: "-1",
            384: "+1",
            256: "+2",
            448: "+3",
            
            # --- Legacy / Other Models ---
            0:   "0",
            512: "-2",
            736: "-4",
            704: "-3",
            480: "+4",
        }

        # Updated Color Map (Final Verified)
        COLOR_MAP = {
            # --- Negative Values (High IDs) ---
            1248: "-4",  # Verified (New)
            1216: "-3",  # Verified
            1024: "-2",  # Verified
            384:  "-1",  # Verified
            
            # --- Center ---
            0:    "0",   # Standard
            
            # --- Positive Values (Standard IDs) ---
            128:  "+1",  # Verified
            256:  "+2",  # Verified
            192:  "+3",  # Verified
            224:  "+4",  # Verified
            
            # --- Legacy / Fallback (Keep for older cameras) ---
            35: "-4", 
            28: "-2", 
            8:  "-1"
        }

        # Grain Maps
        GRAIN_ROUGH_MAP = {
            64: "Strong",
            32: "Weak",
            0: "Off"
        }
        GRAIN_SIZE_MAP = {
            32: "Large",
            16: "Small"
        }

        # --- LOGIC ---
        
        # Helper: Clean Integer
        val_int = self._clean_int(value)

        # 1. Dynamic Range
        if tag in ["DevelopmentDynamicRange", "DynamicRangeSetting", "DynamicRange"]:
            if val_int is not None:
                if val_int == 0: return "Auto", raw_str
                return f"DR{val_int}", raw_str
            return raw_str, raw_str

        # 2. Highlight & Shadow Tone
        if tag in ["HighlightTone", "ShadowTone"]:
            try:
                val_num = float(value)
                if abs(val_num) >= 8: 
                    decoded = val_num / -16.0
                    return f"{'+' if decoded > 0 else ''}{decoded:g}", raw_str
                return f"{'+' if val_num > 0 else ''}{val_num:g}", raw_str
            except:
                pass
            return raw_str, raw_str

        # 3. WB Shift
        if tag in ["WBShift", "WhiteBalanceFineTune"]:
            try:
                parts = raw_str.split()
                if len(parts) >= 2:
                    r_val = float(parts[0]) 
                    b_val = float(parts[1])
                    if abs(r_val) > 10 or abs(b_val) > 10:
                        r_val /= 20.0
                        b_val /= 20.0
                    
                    r_val = 0 if r_val == 0 else int(r_val) if r_val.is_integer() else r_val
                    b_val = 0 if b_val == 0 else int(b_val) if b_val.is_integer() else b_val
                    return f"R:{r_val}, B:{b_val}", raw_str
            except:
                pass
            return raw_str, raw_str

        # 4. Clarity
        if tag == "Clarity":
            if val_int is not None:
                # User Rule: Final = Raw / 1000 (Direct Mapping)
                # "If your current code does Raw / -1000, change it to Raw / 1000."
                val_calc = val_int
                if abs(val_calc) >= 100:
                    val_calc = val_calc / 1000.0
                
                decoded = val_calc # Direct
                return f"{'+' if decoded > 0 else ''}{decoded:g}", raw_str
            return raw_str, raw_str

        # 5. Sharpness
        if tag == "Sharpness":
            if val_int is not None:
                return SHARPNESS_MAP.get(val_int, f"Unknown ({val_int})"), raw_str
            return raw_str, raw_str

        # 6. Color / Saturation
        if tag in ["Color", "Saturation"]:
            if val_int is not None:
                return COLOR_MAP.get(val_int, f"Unknown ({val_int})"), raw_str
            return raw_str, raw_str
            
        # ... (Film Sim unchanged) ...

        # 10. Noise Reduction
        if tag == "NoiseReduction":
             if val_int is not None:
                return NR_MAP.get(val_int, f"Unknown ({val_int})"), raw_str
             return raw_str, raw_str

        # 7. Film Simulation
        if tag in ["FilmMode", "FilmSimulation"]:
            if val_int is not None and val_int in FILM_SIM_MAP:
                return FILM_SIM_MAP[val_int], raw_str
            return raw_str, raw_str

        # 8. White Balance
        if tag == "WhiteBalance":
            if val_int is not None:
                wb_name = WB_MAP.get(val_int, raw_str)
                if val_int == 4080 and extra_data and "MakerNotes:ColorTemperature" in extra_data:
                    kelvin = extra_data["MakerNotes:ColorTemperature"]
                    return f"{wb_name} ({kelvin}K)", raw_str
                return wb_name, raw_str
            return raw_str, raw_str

        # 9. Chrome FX
        if tag in ["ColorChromeEffect", "ColorChromeFXBlue"]:
            if val_int is not None and val_int in CHROME_FX_MAP:
                return CHROME_FX_MAP[val_int], raw_str
            return raw_str, raw_str
            
        # 10. Noise Reduction
        if tag == "NoiseReduction":
             if val_int is not None and val_int in NR_MAP:
                return NR_MAP[val_int], raw_str
             return raw_str, raw_str
        
        # 11. Grain Helpers
        if tag == "GrainEffectRoughness":
            if val_int is not None:
                return GRAIN_ROUGH_MAP.get(val_int, raw_str), raw_str
        
        if tag == "GrainEffectSize":
            if val_int is not None:
                return GRAIN_SIZE_MAP.get(val_int, raw_str), raw_str

        return raw_str, raw_str

    def extract(self, image_path):
        files = [image_path]
        
        tags_to_extract = [
            "FilmMode", 
            "FilmSimulation",
            "DevelopmentDynamicRange", 
            "DynamicRangeSetting",     
            "DynamicRange",            
            "WhiteBalance",
            "WhiteBalanceFineTune",
            "WBShift", 
            "ColorTemperature",
            "HighlightTone",
            "ShadowTone",
            "Color",
            "Saturation",
            "NoiseReduction",
            "Sharpness",
            "Clarity",
            "GrainEffectRoughness", 
            "GrainEffectSize",      
            "GrainEffect",          
            "ColorChromeEffect",
            "ColorChromeFXBlue",
            "Make",
            "Model"
        ]

        try:
            with exiftool.ExifToolHelper(executable=self.exiftool_path) as et:
                # Use -n to get numerical values for robust mapping
                metadata_list = et.get_tags(files, tags=tags_to_extract, params=["-n"])

                if not metadata_list:
                    return None
                
                raw_data = metadata_list[0]
                
                def get_val_raw(tag_candidates):
                    if isinstance(tag_candidates, str):
                        tag_candidates = [tag_candidates]
                    for t in tag_candidates:
                        keys = [f"MakerNotes:{t}", f"Composite:{t}", f"EXIF:{t}", t]
                        for k in keys:
                            if k in raw_data:
                                return raw_data[k]
                    return None

                result = {}
                debug_info = {}

                def set_res(key, tag, val=None, extra=None):
                    if val is None:
                        val = get_val_raw(tag)
                    decoded, raw = self._decode_value(tag if isinstance(tag, str) else tag[0], val, extra)
                    result[key] = decoded
                    debug_info[key] = raw

                # 1. Film Simulation
                set_res("Film Simulation", ["FilmMode", "FilmSimulation"])

                # 2. Grain Effect
                raw_rough = get_val_raw("GrainEffectRoughness")
                raw_size = get_val_raw("GrainEffectSize")
                d_rough, r_rough = self._decode_value("GrainEffectRoughness", raw_rough)
                d_size, r_size = self._decode_value("GrainEffectSize", raw_size)
                
                if raw_rough is not None and raw_size is not None:
                     result["Grain Effect"] = f"{d_rough} / {d_size}"
                     debug_info["Grain Effect"] = f"{r_rough} / {r_size}"
                else:
                    set_res("Grain Effect", "GrainEffect")

                # 3. Color Chrome Effect
                set_res("Color Chrome Effect", "ColorChromeEffect")

                # 4. Color Chrome FX Blue
                set_res("Color Chrome FX Blue", "ColorChromeFXBlue")

                # 5. White Balance
                set_res("White Balance", "WhiteBalance", extra=raw_data)

                # 6. WB Shift
                set_res("WB Shift", ["WhiteBalanceFineTune", "WBShift"])

                # 7. Dynamic Range
                dr_val = get_val_raw("DevelopmentDynamicRange")
                if dr_val:
                    d, r = self._decode_value("DevelopmentDynamicRange", dr_val)
                    result["Dynamic Range"] = d
                    debug_info["Dynamic Range"] = r
                else:
                    set_res("Dynamic Range", ["DynamicRangeSetting", "DynamicRange"])

                # 8. Highlight Tone
                set_res("Highlight Tone", "HighlightTone")

                # 9. Shadow Tone
                set_res("Shadow Tone", "ShadowTone")

                # 10. Color
                set_res("Color", ["Color", "Saturation"])

                # 11. Sharpness
                set_res("Sharpness", "Sharpness")

                # 12. Noise Reduction
                set_res("Noise Reduction", "NoiseReduction")

                # 13. Clarity
                set_res("Clarity", "Clarity")

                # 14. Camera
                make = get_val_raw("Make") or ""
                model = get_val_raw("Model") or ""
                result["Camera"] = f"{make} {model}".strip()

                return result, debug_info

        except Exception as e:
            return {"Error": str(e)}, {}

if __name__ == "__main__":
    e = FujiSettingsExtractor()
    print("Cloud Version Test")
