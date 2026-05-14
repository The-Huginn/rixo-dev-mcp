"""Service for PDF signature detection instructions."""

from typing import Dict, Any


class SignatureDetectionService:
    """Service for generating signature detection instructions."""

    @staticmethod
    def get_instructions(
        pdf_uuid: str,
        signature_description: str = "Standard signature detection"
    ) -> Dict[str, Any]:
        """
        Generate signature detection instructions for RIXO PDF templates.

        Args:
            pdf_uuid: UUID of the PDF file
            signature_description: Description of the signature to detect

        Returns:
            Dictionary with detection instructions and process details
        """
        return {
            "target_pdf": pdf_uuid,
            "signature_description": signature_description,
            "detection_process_used": [
                "1. Used 'pdftotext -bbox PDF_FILE -' to extract text with coordinates",
                f"2. Searched the output using the signature description: '{signature_description}'",
                "3. Located signature text coordinates in PDF bottom-origin system",
                "4. Applied coordinate inversion: new_y = page_height - original_y",
                "5. Successfully detected signature boxes using inverted coordinates"
            ],
            "agent_instructions": [
                "STEP 1: FIRST confirm with user if this template contains signature fields",
                "STEP 2: If NO signatures needed, skip this process entirely",
                f"STEP 3: If signatures ARE needed, execute the following commands on the NEW PDF ({pdf_uuid}):",
                f"  - Run: pdftotext -bbox \"{pdf_uuid}\" -",
                f"  - Search output based on signature description: '{signature_description}'",
                "  - Extract coordinates from matching <word> tags",
                f"  - Get page height with: pdfinfo \"{pdf_uuid}\" | grep 'Page size'",
                "  - Apply inversion formula: inverted_y = page_height - original_y",
                "STEP 4: Return signature locations with:",
                "  - Page number (0-indexed)",
                "  - X coordinate (unchanged)",
                "  - Y coordinate (inverted)",
                "  - Text pattern that triggered detection"
            ],
            "coordinate_system_note": "PDF uses bottom-origin (0,0 at bottom-left). Invert Y coordinates for top-origin systems.",
            "tools_required": ["pdftotext", "pdfinfo"],
            "successful_test_case": "This process was successfully tested on ecdbecd6-074b-455c-af62-88e2ebf1d74f with 'Váš podpis smlouvy' pattern"
        }
