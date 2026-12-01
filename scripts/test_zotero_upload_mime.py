"""Desktop may detect ZIP bytes using the Windows MIME alias on upload."""
from pathlib import Path
import unittest
from unittest.mock import Mock, call

from zotero_client import Client, ZoteroError


class UploadMimeTests(unittest.TestCase):
    def client(self, actual_type, final_type='application/zip'):
        client = Client.__new__(Client)
        client.call = Mock(return_value={'success': ['ZIPKEY12']})
        client.item = Mock(side_effect=[
            {'data': {'key': 'ZIPKEY12', 'version': 7, 'contentType': actual_type}},
            {'data': {'key': 'ZIPKEY12', 'version': 8, 'contentType': final_type}},
        ])
        return client

    def test_requested_zip_type_is_restored_after_windows_detection(self):
        client = self.client('application/x-zip-compressed')
        client.upload({'data': {'key': 'ZIPKEY12', 'contentType': 'application/zip'}}, Path('source.zip'))
        self.assertIn(call('update_item', {'key': 'ZIPKEY12', 'version': 7,
                                        'contentType': 'application/zip'}), client.call.call_args_list)
        self.assertEqual(client.item.call_count, 2)

    def test_correct_zip_type_does_not_need_metadata_write(self):
        client = self.client('application/zip')
        client.upload({'data': {'key': 'ZIPKEY12', 'contentType': 'application/zip'}}, Path('source.zip'))
        self.assertEqual(client.call.call_count, 1)

    def test_pdf_type_is_not_rewritten(self):
        client = self.client('application/pdf')
        client.upload({'data': {'key': 'PDFKEY12', 'contentType': 'application/pdf'}}, Path('paper.pdf'))
        self.assertEqual(client.call.call_count, 1)
        client.item.assert_not_called()

    def test_unretained_canonical_zip_type_blocks_success(self):
        client = self.client('application/x-zip-compressed', 'application/x-zip-compressed')
        with self.assertRaisesRegex(ZoteroError, 'ZIP MIME'):
            client.upload({'data': {'key': 'ZIPKEY12', 'contentType': 'application/zip'}}, Path('source.zip'))


if __name__ == '__main__':
    unittest.main()
