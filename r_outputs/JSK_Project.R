##########################################################################
# MSBA 310 - Term Project
# What drives apartment prices in Lebanon? A predictive pricing model for
# JSK Real Estate
# John Naassan, Joy Khalil, Anthony Chamoun
##########################################################################

library(readxl)
library(car)
library(rpart)
library(rpart.plot)

pred_error <- function(actual, pred) {
  mape <- mean(abs((actual - pred) / actual)) * 100
  mae <- mean(abs(actual - pred))
  RMSE <- sqrt(mean((actual - pred)^2))
  vec <- c(mape, mae, RMSE)
  names(vec) <- c("MAPE", "MAE", "RMSE")
  return(vec)
}

#################### 1. IMPORT ####################
# Cleaned and audited data (December 2026): 2,445 listings -> 2,217
apt=read_excel("JSK_Apartments_For_Sale_Lebanon.xlsx", sheet="Model Data")
apt=as.data.frame(apt)
dim(apt)
str(apt)

#################### 2. PRE-PROCESSING ####################
# 2.1 Missing values: none left after the audit
colSums(is.na(apt))

# 2.2 Furnishing: unit_condition and furnishing_level are combined into one variable.
# furnishing_level is "not applicable" exactly when the apartment is unfurnished or unfinished,
# so using both would give perfect multicollinearity. Semi-furnished (53 listings) is grouped
# with furnished at its furnishing level.
table(apt$unit_condition, apt$furnishing_level)
apt$furnishing=apt$furnishing_level
apt$furnishing[apt$unit_condition=="unfurnished"]="unfurnished"
apt$furnishing[apt$unit_condition=="unfinished"]="unfinished"
table(apt$furnishing)

# 2.3 Factors and reference levels
apt$price_zone=relevel(as.factor(apt$price_zone), ref="B03")        # central Beirut (Achrafieh, Hamra, Verdun)
apt$furnishing=relevel(as.factor(apt$furnishing), ref="unfurnished")
apt$property_subtype=relevel(as.factor(apt$property_subtype), ref="standard apartment")

# 2.4 Price per m2 (for exploration)
apt$price_m2=apt$price/apt$indoor_area_m2

# 2.5 Outliers: 1.5*IQR rule on log(price per m2)
lp=log(apt$price_m2)
q1=quantile(lp,0.25); q3=quantile(lp,0.75); iqr=q3-q1
out=lp<q1-1.5*iqr | lp>q3+1.5*iqr
sum(out)
table(apt$price_zone[out])
# Most flagged listings are in Downtown Beirut (B01) or are large high-end units. Every listing was
# checked against the JSK page during the audit, so these are real asking prices, not errors.
# They are kept: price_zone captures the Downtown premium.

#################### 3. EXPLORATION ####################
summary(apt$price); sd(apt$price)
summary(apt$price_m2)

par(mfrow=c(1,3))
hist(apt$price, col="red", main="Histogram of Price", xlab="Price (USD)")
hist(log(apt$price), col="red", main="Histogram of log(Price)", xlab="log(Price)")
boxplot(apt$price, col="blue", main="Boxplot of Price")
par(mfrow=c(1,1))
qqnorm(apt$price, pch=16, col="blue", main="Normal Q-Q Plot for Price"); qqline(apt$price, col="red")
qqnorm(log(apt$price), pch=16, col="blue", main="Normal Q-Q Plot for log(Price)"); qqline(log(apt$price), col="red")

aggregate(price_m2~price_zone, data=apt, mean)
aggregate(price_m2~furnishing, data=apt, mean)
aggregate(price_m2~property_subtype, data=apt, mean)
par(mfrow=c(1,3))
boxplot(price_m2~price_zone, data=apt, col="red", main="Price per m2 by price zone", las=2)
boxplot(price_m2~furnishing, data=apt, col="pink", main="Price per m2 by furnishing", las=2)
boxplot(price_m2~sea_view, data=apt, col="green", main="Price per m2 by sea view")
par(mfrow=c(1,1))

prop.table(table(apt$price_zone))
barplot(sort(prop.table(table(apt$price_zone))), col="pink", main="Listings by price zone", las=2)

num_var=apt[,c("price","indoor_area_m2","bedrooms","bathrooms","terrace_area_m2","garden_area_m2",
               "parking_spaces","dist_to_beirut")]
round(cor(num_var),3)
par(mfrow=c(1,2))
plot(price~indoor_area_m2, data=apt, pch=19, col="blue", main="Price vs Indoor area")
abline(lm(price~indoor_area_m2, data=apt), col="red")
plot(price_m2~dist_to_beirut, data=apt, pch=19, col="blue", main="Price per m2 vs Distance from Beirut")
abline(lm(price_m2~dist_to_beirut, data=apt), col="red")
par(mfrow=c(1,1))

#################### 4. PARTITION ####################
set.seed(100)
split=sample(1:2, nrow(apt), replace = TRUE, prob=c(0.7, 0.3))
train=apt[split==1, ]
val=apt[split==2, ]
nrow(train); nrow(val)

#################### 5. MODELS ####################
# MODEL 1: baseline (size only)
lm.fit1=lm(price~indoor_area_m2+bedrooms+bathrooms, data=train)
summary(lm.fit1)
pred1=predict(lm.fit1, val)

# MODEL 2: full linear model
lm.fit2=lm(price~indoor_area_m2+bedrooms+bathrooms+price_zone+dist_to_beirut+property_subtype+furnishing+
             terrace_area_m2+garden_area_m2+balcony+parking_spaces+new_building+renovated+sea_view+
             mountain_view+helper_room+pool+reception+storage_unit, data=train)
summary(lm.fit2)
vif(lm.fit2)
pred2=predict(lm.fit2, val)
par(mfrow=c(2,2)); plot(lm.fit2); par(mfrow=c(1,1))

# MODEL 3: log-log model (log of price and log of indoor area), all predictors
# price and indoor area are both right-skewed, so their logs are used
lm.fit3=lm(log(price)~log(indoor_area_m2)+bedrooms+bathrooms+price_zone+dist_to_beirut+property_subtype+furnishing+
             terrace_area_m2+garden_area_m2+balcony+parking_spaces+new_building+renovated+sea_view+
             mountain_view+helper_room+pool+reception+storage_unit, data=train)
summary(lm.fit3)
vif(lm.fit3)
pred3=exp(predict(lm.fit3, val))

# MODEL 4: MODEL 3 with log of terrace and garden area
# terrace and garden area are also right-skewed, so their logs are used
# (+1 because most apartments have no terrace or garden: log(0+1)=0)
lm.fit4=lm(log(price)~log(indoor_area_m2)+bedrooms+bathrooms+price_zone+dist_to_beirut+property_subtype+furnishing+
             log(terrace_area_m2+1)+log(garden_area_m2+1)+balcony+parking_spaces+new_building+renovated+sea_view+
             mountain_view+helper_room+pool+reception+storage_unit, data=train)
summary(lm.fit4)
vif(lm.fit4)
pred4=exp(predict(lm.fit4, val))
par(mfrow=c(2,2)); plot(lm.fit4); par(mfrow=c(1,1))

# Multicollinearity (Topic 6): vif(lm.fit4) shows dist_to_beirut with VIF > 10.
# (vif() prints GVIF for every variable. For a numeric variable (Df = 1) GVIF is the usual VIF,
# compared with 10. For a categorical variable GVIF^(1/(2*Df)) is used, compared with sqrt(10) = 3.16.)
# Each price zone covers a fixed distance band from Beirut, so distance and price_zone measure
# the same thing. price_zone is kept and dist_to_beirut is removed.
aggregate(dist_to_beirut~price_zone, data=apt, range)

# MODEL 5: reduced log-log model. dist_to_beirut is removed (multicollinearity) and so are the
# predictors that are not significant in MODEL 4 (p > 0.05): new_building, renovated, reception.
# property_subtype and furnishing are kept because some of their levels are significant.
lm.fit5=lm(log(price)~log(indoor_area_m2)+bedrooms+bathrooms+price_zone+property_subtype+furnishing+
             log(terrace_area_m2+1)+log(garden_area_m2+1)+balcony+parking_spaces+sea_view+mountain_view+
             helper_room+pool+storage_unit, data=train)
summary(lm.fit5)
vif(lm.fit5)
pred5=exp(predict(lm.fit5, val))

# MODEL 6: MODEL 5 + interaction log(indoor area) x Beirut
# Does an extra 1% of area raise the price by a different % inside Beirut than outside?
# beirut = 1 for the 4 Beirut price zones (B01-B04). Only the interaction is added, because the
# Beirut main effect is already in price_zone.
# (An interaction with all 18 price zones was also tried: 17 extra terms, some zones have fewer
# than 15 training listings, and its validation RMSE was worse, so the simpler interaction is used.)
apt$beirut=ifelse(apt$governorate=="Beirut", 1, 0)
train$beirut=ifelse(train$governorate=="Beirut", 1, 0)
val$beirut=ifelse(val$governorate=="Beirut", 1, 0)
lm.fit6=lm(log(price)~log(indoor_area_m2)+log(indoor_area_m2):beirut+bedrooms+bathrooms+price_zone+
             property_subtype+furnishing+log(terrace_area_m2+1)+log(garden_area_m2+1)+balcony+parking_spaces+
             sea_view+mountain_view+helper_room+pool+storage_unit, data=train)
summary(lm.fit6)
anova(lm.fit5, lm.fit6)
pred6=exp(predict(lm.fit6, val))

# MODEL 7: regression tree (CART)
tree=rpart(price~indoor_area_m2+bedrooms+bathrooms+price_zone+dist_to_beirut+property_subtype+furnishing+
             terrace_area_m2+garden_area_m2+balcony+parking_spaces+new_building+renovated+sea_view+
             mountain_view+helper_room+pool+reception+storage_unit, data=train, method="anova", cp=0.001)
printcp(tree)
best_cp=tree$cptable[which.min(tree$cptable[,"xerror"]),"CP"]
tree_pruned=prune(tree, cp=best_cp)
rpart.plot(tree_pruned, type=2, extra=101, fallen.leaves=FALSE, box.palette="GnYlRd",
           shadow.col="gray", branch.lty=3, faclen=3, varlen=0, tweak=1.1, main="Pruned regression tree (MODEL 7)")
pred7=predict(tree_pruned, val)

#################### 6. COMPARISON ####################
comparison=rbind(MODEL1=pred_error(val$price,pred1), MODEL2=pred_error(val$price,pred2),
                 MODEL3=pred_error(val$price,pred3), MODEL4=pred_error(val$price,pred4),
                 MODEL5=pred_error(val$price,pred5), MODEL6=pred_error(val$price,pred6),
                 MODEL7=pred_error(val$price,pred7))
# number of predictors in each model (the tree: variables used in its splits)
Predictors=c(length(attr(terms(lm.fit1),"term.labels")), length(attr(terms(lm.fit2),"term.labels")),
             length(attr(terms(lm.fit3),"term.labels")), length(attr(terms(lm.fit4),"term.labels")),
             length(attr(terms(lm.fit5),"term.labels")), length(attr(terms(lm.fit6),"term.labels")),
             length(unique(tree_pruned$frame$var))-1)
comparison=cbind(Predictors, comparison)
round(comparison,2)
mean(val$price)

#################### 7. SELECTED MODEL (MODEL 6) ####################
summary(lm.fit6)
round(exp(coef(lm.fit6)),3)
round(exp(confint(lm.fit6)),3)
par(mfrow=c(2,2)); plot(lm.fit6); par(mfrow=c(1,1))

# price elasticity of indoor area outside and inside Beirut
b=coef(lm.fit6)
elasticity=c(Outside_Beirut=b["log(indoor_area_m2)"], Beirut=b["log(indoor_area_m2)"]+b["log(indoor_area_m2):beirut"])
round(elasticity,3)

#################### 8. EXPORT RESULTS FOR THE STREAMLIT APP ####################
# Every number and plot shown in the app is read from these files.
dir.create("r_outputs", showWarnings=FALSE)

# 8.1 data with predictions from MODEL 6
apt$Split=ifelse(split==1, "train", "validation")
apt$Predicted=exp(predict(lm.fit6, apt))
apt$Gap_pct=(apt$price-apt$Predicted)/apt$Predicted*100
write.csv(apt, "r_outputs/apartments.csv", row.names=FALSE)

# 8.2 cleaning steps (documented in the audit workbook)
cleaning=data.frame(Step=c("Listings collected","Pages unavailable (price and rooms not verifiable)",
                           "At least one field blank or unknown"),
                    Rows=c(2445, 2438, nrow(apt)))
cleaning$Removed=c(0, -diff(cleaning$Rows))
write.csv(cleaning, "r_outputs/cleaning.csv", row.names=FALSE)
write.csv(data.frame(n_outliers=sum(out)), "r_outputs/outliers.csv", row.names=FALSE)

# 8.3 exploration
write.csv(data.frame(Statistic=c(names(summary(apt$price)),"SD"),
                     price=c(summary(apt$price), sd(apt$price)),
                     price_m2=c(summary(apt$price_m2), sd(apt$price_m2))),
          "r_outputs/summary_price.csv", row.names=FALSE)
zone_tab=aggregate(price_m2~price_zone, data=apt, mean)
zone_tab$Listings=as.vector(table(apt$price_zone)[as.character(zone_tab$price_zone)])
write.csv(zone_tab, "r_outputs/zone_price.csv", row.names=FALSE)
write.csv(aggregate(price_m2~furnishing, data=apt, mean), "r_outputs/furnishing_price.csv", row.names=FALSE)
write.csv(round(cor(num_var),3), "r_outputs/correlations.csv")

# 8.4 models
write.csv(round(comparison,2), "r_outputs/model_comparison.csv")
write.csv(data.frame(mean_validation_price=mean(val$price), n_train=nrow(train), n_val=nrow(val)),
          "r_outputs/partition.csv", row.names=FALSE)
s6=summary(lm.fit6)
coefs=data.frame(Term=rownames(s6$coefficients), s6$coefficients, exp_coef=exp(coef(lm.fit6)),
                 exp(confint(lm.fit6)), check.names=FALSE)
write.csv(coefs, "r_outputs/coefficients_model6.csv", row.names=FALSE)
write.csv(data.frame(R2=s6$r.squared, Adj_R2=s6$adj.r.squared, F=s6$fstatistic[1], df1=s6$fstatistic[2],
                     df2=s6$fstatistic[3], p_value=pf(s6$fstatistic[1], s6$fstatistic[2], s6$fstatistic[3], lower.tail=FALSE),
                     sigma=s6$sigma, t_crit=qt(0.975, s6$fstatistic[3])),
          "r_outputs/fit_model6.csv", row.names=FALSE)
write.csv(vcov(lm.fit6), "r_outputs/vcov_model6.csv")
write.csv(vif(lm.fit4), "r_outputs/vif_model4.csv")
write.csv(vif(lm.fit5), "r_outputs/vif_model5.csv")
write.csv(as.data.frame(anova(lm.fit5, lm.fit6)), "r_outputs/anova_model5_model6.csv")
write.csv(data.frame(Area=c("Outside Beirut","Beirut"), Elasticity=elasticity),
          "r_outputs/elasticity.csv", row.names=FALSE)
writeLines(capture.output(summary(lm.fit6)), "r_outputs/summary_model6.txt")
writeLines(capture.output(summary(lm.fit4)), "r_outputs/summary_model4.txt")

# 8.5 plots
png("r_outputs/plot_hist.png", width=1400, height=600, res=130)
par(mfrow=c(1,2))
hist(apt$price, col="red", main="Histogram of Price", xlab="Price (USD)")
hist(log(apt$price), col="red", main="Histogram of log(Price)", xlab="log(Price)")
dev.off()
png("r_outputs/plot_qq.png", width=1400, height=600, res=130)
par(mfrow=c(1,2))
qqnorm(apt$price, pch=16, col="blue", main="Normal Q-Q Plot for Price"); qqline(apt$price, col="red")
qqnorm(log(apt$price), pch=16, col="blue", main="Normal Q-Q Plot for log(Price)"); qqline(log(apt$price), col="red")
dev.off()
png("r_outputs/plot_boxplots.png", width=1600, height=650, res=130)
par(mfrow=c(1,3))
boxplot(price_m2~price_zone, data=apt, col="red", main="Price per m2 by price zone", las=2, xlab="")
boxplot(price_m2~furnishing, data=apt, col="pink", main="Price per m2 by furnishing", las=2, xlab="")
boxplot(price_m2~sea_view, data=apt, col="green", main="Price per m2 by sea view")
dev.off()
png("r_outputs/plot_scatter.png", width=1400, height=600, res=130)
par(mfrow=c(1,2))
plot(price~indoor_area_m2, data=apt, pch=19, col="blue", main="Price vs Indoor area")
abline(lm(price~indoor_area_m2, data=apt), col="red")
plot(price_m2~dist_to_beirut, data=apt, pch=19, col="blue", main="Price per m2 vs Distance from Beirut")
abline(lm(price_m2~dist_to_beirut, data=apt), col="red")
dev.off()
png("r_outputs/plot_diagnostics.png", width=1400, height=1100, res=130)
par(mfrow=c(2,2)); plot(lm.fit6)
dev.off()
png("r_outputs/plot_tree.png", width=3400, height=1400, res=150)
rpart.plot(tree_pruned, type=2, extra=101, fallen.leaves=FALSE, box.palette="GnYlRd",
           shadow.col="gray", branch.lty=3, faclen=3, varlen=0, tweak=1.1, main="Pruned regression tree (MODEL 7)")
dev.off()
file.copy("JSK_Project.R", "r_outputs/JSK_Project.R", overwrite=TRUE)
