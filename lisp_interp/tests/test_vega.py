"""vega-plot / vega-html: the HTML that draws a Vega or Vega-Lite specification, with its signals."""

from support import *  # noqa: F401,F403
import html
import json
import re


class TestVega(LispTestCase):

    def setUp(self):
        super().setUp()
        self.run_lisp('(load "vega.lsp")')

    def page(self, args):
        """The page inside the iframe's srcdoc, as the browser would read it."""
        frame = str(self.run_lisp('(vega-html %s)' % args))
        self.assertTrue(frame.startswith("<iframe"))
        return html.unescape(re.search(r'srcdoc="(.*?)"></iframe>', frame, re.S).group(1))

    def embedded(self, page, tag_id):
        return json.loads(re.search(r'id="%s">(.*?)</script>' % tag_id, page, re.S).group(1))

    def test_a_hash_table_spec_is_embedded_as_json(self):
        page = self.page('(parse-json "{\\"mark\\": \\"bar\\", \\"width\\": 300}")')
        self.assertEqual(self.embedded(page, "spec"), {"mark": "bar", "width": 300})
        self.assertIn("vega-embed", page)

    def test_a_json_string_works_too(self):
        page = self.page('"{\\"width\\": 5}"')
        self.assertEqual(self.embedded(page, "spec"), {"width": 5})

    def test_signals_start_values_are_passed_on(self):
        page = self.page('(parse-json "{}") :signals \'(("cutoff" 50) ("color" "red"))')
        self.assertEqual(self.embedded(page, "signals"), [["cutoff", 50], ["color", "red"]])

    def test_text_that_would_end_the_script_tag_is_escaped(self):
        page = self.page('(parse-json "{\\"title\\": \\"</script><b>\\"}")')
        self.assertEqual(self.embedded(page, "spec"), {"title": "</script><b>"})
        self.assertEqual(page.count("</script>"), 6)      

    def test_text_that_is_not_json_is_an_error(self):
        with self.assertRaises(Exception):
            self.run_lisp('(vega-html "{not json")')

    def test_the_frame_height_is_a_key(self):
        frame = str(self.run_lisp('(vega-html "{}" :frame-height 700)'))
        self.assertIn('height="700"', frame)
