"""
Test for BusinessAdvisor agent.
"""

import asyncio
import os
from agent.business_advisor import BusinessAdvisor


os.environ.setdefault("SARVAM_API_KEY", "test-key")


async def main():
    async with BusinessAdvisor() as advisor:
        response = await advisor.ask(
            question="Why are my sales decreasing?",
            user_id="user_123",
            business_id="biz_456"
        )

    print("OBSERVED DATA:")
    print(response.observed_data)
    print()
    print("CALCULATED INSIGHTS:")
    print(response.calculated_insights)
    print()
    print("RECOMMENDATIONS:")
    print(response.recommendations)
    print()
    print("UNCERTAINTIES:")
    print(response.uncertainties)
    print()
    print("DATA SOURCES:")
    print(response.data_sources)


if __name__ == "__main__":
    asyncio.run(main())


