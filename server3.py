import asyncio
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool

app = FastAPI()


# --- helpers (sync functions wrapped later) ---

def fetch_contrib(material_id: str):
    from mpcontribs.client import Client
    client = Client()
    print(f"Fetching contribution data for {material_id}...")
    return client.query_contributions({"identifier": material_id})


def fetch_core(material_id: str):
    from pymatgen.electronic_structure.core import Spin
    from mp_api.client import MPRester

    print(f"Fetching core data for {material_id}...")
    with MPRester() as mpr:
        summary_doc = mpr.materials.summary.search(
            material_ids=[material_id]
        )[0]
        task_id = str(summary_doc.dos.total[Spin.up].task_id)
        task_doc = mpr.materials.tasks.search(
            task_ids=[task_id]
        )[0]
    return task_doc


# --- timeout wrapper ---

async def safe_call(func, material_id: str, timeout: float):
    try:
        return await asyncio.wait_for(
            run_in_threadpool(func, material_id),
            timeout=timeout
        )
    except asyncio.TimeoutError:
        return {"error": "timeout"}
    except Exception as e:
        return {"error": str(e)}


# --- main endpoint ---

@app.get("/test-sync")
def test_sync():
    return {
        "contrib": fetch_contrib("mp-149"),
        "core": fetch_core("mp-149"),
    }

@app.get('/materials/{material_id}/profile')
async def both_datasets(material_id: str):
    contrib_task = safe_call(fetch_contrib, material_id, timeout=15)
    core_task = safe_call(fetch_core, material_id, timeout=15)

    contrib_result, core_result = await asyncio.gather(
        contrib_task,
        core_task
    )

    return {
        "contributed": contrib_result,
        "core": core_result
    }

if __name__ == '__main__':
    import uvicorn
    uvicorn.run(app)