import requests

class GenuityClient:
    def __init__(self, base_url: str):
        self.base_url = base_url

    def get_dataset(self, dataset_id: str):
        return requests.get(f"{self.base_url}/datasets/{dataset_id}").json()
