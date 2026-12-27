import unittest
from unittest.mock import MagicMock, patch

import whatsapp_service as ws


class WhatsAppServiceDeliveryTest(unittest.TestCase):
    @patch("whatsapp_service.supabase")
    @patch("whatsapp_service.Client")
    def test_send_certificate_delivery_media_success(self, mock_client_cls, _mock_supabase):
        mock_client = MagicMock()
        mock_client.messages.create.return_value.sid = "SM123"
        mock_client_cls.return_value = mock_client

        with patch.object(ws, "TWILIO_ACCOUNT_SID", "sid"), patch.object(ws, "TWILIO_AUTH_TOKEN", "token"), patch.object(
            ws, "TWILIO_WHATSAPP_NUMBER", "whatsapp:+10000000000"
        ):
            result = ws.send_certificate_delivery(
                to="+911234567890",
                student_name="Aarav",
                learning_archetype="Strategic Thinker",
                delivery_mode="media",
                file_url="https://example.com/cert.pdf",
                status_callback_url="https://example.com/callback",
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["sid"], "SM123")

    @patch("whatsapp_service.supabase")
    @patch("whatsapp_service.Client")
    def test_retry_then_success(self, mock_client_cls, _mock_supabase):
        mock_client = MagicMock()
        mock_client.messages.create.side_effect = [Exception("temp failure"), MagicMock(sid="SM456")]
        mock_client_cls.return_value = mock_client

        with patch.object(ws, "TWILIO_ACCOUNT_SID", "sid"), patch.object(ws, "TWILIO_AUTH_TOKEN", "token"), patch.object(
            ws, "TWILIO_WHATSAPP_NUMBER", "whatsapp:+10000000000"
        ):
            result = ws.send_whatsapp_message_template(
                to="+911234567890",
                template_name="certificate_delivery_link",
                template_context={
                    "student_name": "Aarav",
                    "learning_archetype": "Innovator",
                    "download_url": "https://example.com/private-link",
                },
                max_retries=2,
            )

        self.assertTrue(result["success"])
        self.assertEqual(result["attempt"], 2)

    @patch("whatsapp_service.supabase")
    def test_status_callback_update(self, _mock_supabase):
        ws.update_delivery_status("SM999", "delivered", None, None)
        self.assertEqual(ws._delivery_status_cache["SM999"]["status"], "delivered")


if __name__ == "__main__":
    unittest.main()
