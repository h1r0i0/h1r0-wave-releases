import unittest

from miniplayer.ui.anim import InteractionMotion


class ButtonMotionTests(unittest.TestCase):
    def test_switch_cancels_old_pulses_before_new_preview(self):
        motion = InteractionMotion()
        motion.trigger('previous', (10, 20))
        motion.step(.08, None, 'settings', 'smooth')
        motion.configure({'button_effect': 'bounce'})
        motion.trigger('s:effect_preview')
        self.assertEqual(motion.pulse('previous'), 0.)
        self.assertNotIn('previous', motion.origins)
        self.assertEqual(motion.pulse('s:effect_preview'), 1.)
        motion.step(.33, None, 'settings', 'smooth')
        self.assertFalse(motion.pulses)
        self.assertFalse(motion.origins)

    def test_same_effect_keeps_progress_and_none_stops_new_triggers(self):
        motion = InteractionMotion()
        motion.trigger('play', (10, 20))
        motion.step(.08, None, 'player', 'smooth')
        motion.configure({'button_effect': 'press', 'effect_speed': 150})
        self.assertAlmostEqual(motion.pulse('play'), .75 ** 3)
        self.assertEqual(motion.origins['play'], (10, 20))
        motion.configure({'button_effect': 'none'})
        motion.trigger('play')
        self.assertFalse(motion.pulses)
        self.assertFalse(motion.origins)
