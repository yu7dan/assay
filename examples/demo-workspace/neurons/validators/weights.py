def pay_pool(weights, uid_of, shares, perc):
    earned = {uid_of[h]: share for h, share in shares.items()
              if h in uid_of and h != EMISSION_CONTROL_HOTKEY}
    total = sum(earned.values())
    weights[uid] += perc * share / total
