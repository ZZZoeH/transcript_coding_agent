"""Rare-class metrics must expose missed positives rather than reward majority guessing."""
import unittest
from unittest.mock import patch
from tools import summarize_luna_fewshot_dev80 as analysis


class FewShotMetricTests(unittest.TestCase):
    def test_all_no_predictions_have_high_accuracy_but_half_balanced_accuracy(self):
        pairs={'a':('yes','no'),'b':('no','no'),'c':('no','no'),'d':('no','no')};ids=list(pairs)
        self.assertEqual(analysis.categorical_statistic(pairs,['yes','no'],'accuracy')(ids),.75)
        self.assertEqual(analysis.categorical_statistic(pairs,['yes','no'],'balanced_accuracy')(ids),.5)
        self.assertEqual(analysis.categorical_statistic(pairs,['yes','no'],'recall:yes')(ids),0.)
        self.assertEqual(analysis.categorical_statistic(pairs,['yes','no'],'kappa')(ids),0.)
    def test_draw_without_rare_positive_is_undefined_for_balanced_accuracy(self):
        pairs={'a':('yes','yes'),'b':('no','no')}
        self.assertIsNone(analysis.categorical_statistic(pairs,['yes','no'],'balanced_accuracy')(['b','b']))
        self.assertIsNone(analysis.categorical_statistic(pairs,['yes','no'],'recall:yes')(['b','b']))
    def test_false_positive_and_abstained_positive_are_counted_explicitly(self):
        result=analysis.distribution({'a':('yes',None),'b':('no','yes'),'c':('no','no')},['yes','no'])
        self.assertEqual(result['false_positives'],1);self.assertEqual(result['false_negatives'],1)
        self.assertEqual(result['abstentions'],1);self.assertEqual(result['per_class']['yes']['recall'],0.)
    def test_bootstrap_does_not_turn_undefined_draws_into_perfect_scores(self):
        result=analysis.interval(['a','b'],lambda cs:None if 'a' not in cs else .5,[['b','b'],['a','b'],['a','a']])
        self.assertEqual(result['bootstrap_undefined_rounds'],1);self.assertEqual(result['bootstrap_valid_rounds'],2)
        self.assertEqual(result['ci95'],[.5,.5])
    def test_incomplete_development_cannot_be_scored(self):
        with patch.object(analysis,'design',return_value={}),patch.object(analysis,'read',return_value={'status':'running'}),patch.object(analysis,'load_records') as records:
            with self.assertRaisesRegex(ValueError,'must complete'):analysis.main()
            records.assert_not_called()


if __name__=='__main__':unittest.main()
