import copy
import unittest
from poolwitness import ASSETS, evaluate

MINT = ASSETS['USDC'][1]


def pool(addr, dex, price, side='quote_token', volume=5000):
    other = 'solana_other'
    return {'attributes': {'address': addr, 'name': addr, 'base_token_price_usd': '5000', 'quote_token_price_usd': '5000',
            side+'_price_usd': price, 'reserve_in_usd': '120000', 'transactions': {'h1': {'buys': 3,'sells': 2}},
            'volume_usd': {'h1': volume}}, 'relationships': {key: {'data': {'id': value}} for key,value in
            [('dex', dex), ('base_token', 'solana_'+MINT if side=='base_token' else other),
             ('quote_token','solana_'+MINT if side=='quote_token' else other)]}}


def snap(pools):
    return {'markets': {'usd-coin': {'usd': 1.0,'last_updated_at': 1_700_000_000}},'pools': {'USDC': pools},
            'captured_at':'2023-11-14T22:13:20+00:00','pool_urls':{'USDC':'example'},'market_url':'example'}


class EvidenceTests(unittest.TestCase):
    def test_orientation_dedup_and_family_weights(self):
        rows=[pool('A','raydium-clmm',1.001),pool('A','raydium-clmm',1.001),
              pool('B','raydium-cpmm',0.999,'base_token'),pool('C','orca',1.0002)]
        row=evaluate('USDC',snap(rows))
        self.assertEqual(row['status'],'WITHIN BAND')
        self.assertAlmostEqual(row['consensus'],1.0001)
        self.assertEqual(row['excluded'],{'duplicate pool':1})
        self.assertEqual(len(row['families']),2)

    def test_activity_and_stale_reference(self):
        observation=snap([pool('A','raydium',1),pool('B','orca',1.02,volume=4)])
        self.assertEqual(evaluate('USDC',observation)['status'],'THIN COVERAGE')
        stale=copy.deepcopy(observation)
        stale['markets']['usd-coin']['last_updated_at']-=901
        self.assertEqual(evaluate('USDC',stale)['status'],'REFERENCE UNAVAILABLE')

    def test_spread_even_when_midpoint_equals_reference(self):
        row=evaluate('USDC',snap([pool('A','raydium',1.009),pool('B','orca',0.991)]))
        self.assertAlmostEqual(row['delta_bps'],0)
        self.assertEqual(row['status'],'REVIEW DIVERGENCE')
        self.assertAlmostEqual(row['spread_bps'],180)

    def test_missing_data_never_signals_agreement(self):
        candidate=snap([])
        for market in [{}, {'usd':0, 'last_updated_at':1700000000}, {'usd':1, 'last_updated_at':1700000400}]:
            candidate['markets']['usd-coin']=market
            self.assertEqual(evaluate('USDC',candidate)['status'],'REFERENCE UNAVAILABLE')


if __name__=='__main__':
    unittest.main()
