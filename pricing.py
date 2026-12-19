def recommend_price(
    current_price,
    occupancy,
    competitor_price
):
    if current_price <= 0 or competitor_price <= 0:
        raise ValueError("Prices must be positive")

    if not 0 <= occupancy <= 1:
        raise ValueError("Occupancy must be between 0 and 1")

    if occupancy < 0.50:
        return round(competitor_price * 0.95, 2)

    elif occupancy > 0.80:
        return round(current_price * 1.10, 2)

    return current_price


if __name__ == "__main__":
    print(recommend_price(150, 0.40, 140))
