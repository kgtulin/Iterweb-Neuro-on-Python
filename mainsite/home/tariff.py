
from home.billing import fmt_num
from home.model import NeuralNetwork, Tariff
from home.tools import con_log

def get_tariffs():

    neural_networks = NeuralNetwork.objects.all()
    result = []

    for network in neural_networks:

        if not network.active: continue
        if network.tariffs.count()==0 :continue
        
        nn_record = {"id": network.pk, "real_name":str, "title":network.title, "tariffs": [], "a":network.active}
        result.append(nn_record)

        tariff_list = network.tariffs.all()

        for tariff in tariff_list:

            if not tariff.active: continue
            
            nn_record["tariffs"].append({
                "id": tariff.pk,
                "name": tariff.name,
                "title": tariff.title,
                "day_count": tariff.day_count,
                "mont_count": tariff.month_count,
                "monthly_cost": fmt_num(tariff.monthly_cost),
                "cost": fmt_num(tariff.cost),
                "economy": fmt_num(tariff.economy),
                "active": tariff.active
            })
    return result  
        