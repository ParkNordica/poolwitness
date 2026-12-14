# PoolWitness

A read-only Solana price-monitoring agent. It checks whether independent exchange families agree with CoinGecko's USD price for wrapped SOL and USDC. A token can appear on either side of a pool, and one exchange can list dozens of pools. PoolWitness matches the Solana mint on the correct side and gives each qualifying exchange family one vote.

[Recorded report](index.html) · [One-minute walkthrough](PoolWitness-demo.mp4) · [Complete original project](PoolWitness-Long-Tail-Projekt.zip)

![Recorded price comparison for USDC and wrapped SOL](overview.png)

## What the agent found

On 14 December 2026 at 12:39:30 UTC, 12 of the 20 sampled USDC pools qualified. Eleven belonged to Raydium and one to Orca. The median of those two families was 0.81 basis points below the market reference, with a 2.01 basis point spread. For wrapped SOL, eight pools across three exchange families qualified, with a 19.23 basis point spread. The report links to each qualifying pool.

![USDC evidence by exchange family](usdc.png)

## Run the recorded example

Download the repository or the complete project ZIP. The flat files in this repository run with Python 3.10 or later and the standard library.

```sh
python3 -m unittest -v test_poolwitness
python3 poolwitness.py --replay sources.json --out replay
```

Open the generated `replay/index.html`. For the original ZIP layout, use `examples/recorded/sources.json` as the replay input. Both layouts use the same snapshot. A copy of the rendered report and its images is already included here for offline viewing.

## Check current pool data

```sh
python3 poolwitness.py --out latest
```

The agent makes three public HTTPS requests, one for the [CoinGecko market reference](https://docs.coingecko.com/reference/simple-price) and one for each mint's Solana pools through the [GeckoTerminal API](https://www.geckoterminal.com/dex-api). It requires no wallet or trading access. If CoinGecko requests a Demo key, set `CG_DEMO_KEY` in the environment. The ZIP includes a blank `.env.example`. A failed request stops the run.

## How to read the findings

The agent filters the first ranked page of pools for each mint. It requires at least 100,000 USD in reported reserves, five trades in the previous hour and 1,000 USD hourly volume. It calculates each exchange family's median price, then takes the median across families. A 50-basis-point family spread or absolute deviation from the reference triggers review. Limited venue coverage or an unavailable reference produces a separate status. The two feeds may share pricing inputs. These are observed prices, and the sample covers only the first ranked page.

| Evidence | File |
| --- | --- |
| Source responses, retrieval time and public API URLs | [sources.json](sources.json) |
| Pool evidence, family medians and resulting decisions | [report.json](report.json) |
| Source acquisition, price checks and replay | [poolwitness.py](poolwitness.py) |
| Report renderer | [report.py](report.py) |
| Automated checks | [test_poolwitness.py](test_poolwitness.py) |

![Wrapped SOL evidence by exchange family](sol.png)

Built on 14 December 2026 with AI coding assistance. Public data by CoinGecko and GeckoTerminal.
