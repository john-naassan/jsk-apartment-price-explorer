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
apt=read_excel("JSK_Apartments_For_Sale_Lebanon_v2.xlsx", sheet="Apartments_For_Sale")
apt=as.data.frame(apt)
n_raw=nrow(apt)
dim(apt)
str(apt)

#################### 2. PRE-PROCESSING ####################
# 2.1 Listings classified as apartments but described as houses / villas / land
wrong_type=grepl("house|villa|land|building", apt$Title, ignore.case=TRUE)
# apartments that only mention "Saifi Village" or that are an apartment / duplex / triplex "in a ... building" are kept
keep_back=grepl("saifi village", apt$Title, ignore.case=TRUE) |
          grepl("(apartment|duplex|triplex).*building", apt$Title, ignore.case=TRUE) |
          grepl("penthouse", apt$Title, ignore.case=TRUE)
wrong_type=wrong_type & !keep_back
sum(wrong_type)
# penthouses are kept and identified with a binary variable (1 = penthouse, 0 = not)
apt$Penthouse=ifelse(grepl("penthouse", apt$Title, ignore.case=TRUE), 1, 0)
table(apt$Penthouse)
apt=apt[!wrong_type, ]
n_type=nrow(apt)

# 2.2 Regions: districts with very few listings are grouped
apt$Region=apt$District
apt$Region[apt$District %in% c("Baabda","Aley")]="Baabda_Aley"
apt$Region[apt$District %in% c("Jbeil","Nahr Ibrahim")]="Jbeil"
apt$Region[apt$District %in% c("Batroun","Koura","Tripoli","Zgharta")]="North"
apt=apt[apt$Region!="Zahle", ]          # only one listing in the Bekaa
n_region=nrow(apt)
table(apt$Region)

# 2.3 Furnishing: semi-furnished grouped with furnished
apt$Furnished=ifelse(apt$Furnished_Final %in% c("Furnished","Semi-furnished"),1,
                     ifelse(apt$Furnished_Final=="Unfurnished",0,NA))
table(apt$Furnished, useNA="always")

# 2.4 Missing values
colSums(is.na(apt[,c("Price_USD","Area_m2","Bedrooms","Bathrooms","Furnished","Floor")]))
# Floor is missing for ~98% of listings -> variable dropped
apt=apt[,c("Ref","Town","Region","Latitude","Longitude","Dist_Beirut_km","Price_USD","Area_m2",
           "Bedrooms","Bathrooms","Furnished","Terrace","Garden","Balcony","Sea_View","Mountain_View",
           "Parking_Spaces","Pool","Duplex","Elevator","Generator","Central_Heating","Helper_Room",
           "Renovated","New_Building","Penthouse","Link")]
apt=na.omit(apt)
n_na=nrow(apt)
dim(apt)

# 2.5 Outliers: 1.5*IQR rule applied to log(price per m2) (price per m2 is right-skewed)
apt$Price_m2=apt$Price_USD/apt$Area_m2
lp=log(apt$Price_m2)
q1=quantile(lp,0.25); q3=quantile(lp,0.75); iqr=q3-q1
out=lp<q1-1.5*iqr | lp>q3+1.5*iqr
sum(out)
apt[out,c("Ref","Town","Price_USD","Area_m2","Price_m2")]
apt=apt[!out, ]
n_out=nrow(apt)
dim(apt)

apt$Region=relevel(as.factor(apt$Region), ref="Beirut")

#################### 3. EXPLORATION ####################
summary(apt$Price_USD); sd(apt$Price_USD)
summary(apt$Price_m2)

par(mfrow=c(1,3))
hist(apt$Price_USD, col="red", main="Histogram of Price", xlab="Price (USD)")
hist(log(apt$Price_USD), col="red", main="Histogram of log(Price)", xlab="log(Price)")
boxplot(apt$Price_USD, col="blue", main="Boxplot of Price")
par(mfrow=c(1,1))
qqnorm(apt$Price_USD, pch=16, col="blue", main="Normal Q-Q Plot for Price"); qqline(apt$Price_USD, col="red")
qqnorm(log(apt$Price_USD), pch=16, col="blue", main="Normal Q-Q Plot for log(Price)"); qqline(log(apt$Price_USD), col="red")

aggregate(Price_m2~Region, data=apt, mean)
aggregate(Price_m2~Furnished, data=apt, mean)
par(mfrow=c(1,3))
boxplot(Price_m2~Region, data=apt, col="red", main="Price per m2 by region", las=2)
boxplot(Price_m2~Furnished, data=apt, col="pink", main="Price per m2 by furnishing")
boxplot(Price_m2~Sea_View, data=apt, col="green", main="Price per m2 by sea view")
par(mfrow=c(1,1))

prop.table(table(apt$Region))
barplot(sort(prop.table(table(apt$Region))), col="pink", main="Listings by region")

num_var=apt[,c("Price_USD","Area_m2","Bedrooms","Bathrooms","Dist_Beirut_km")]
round(cor(num_var),3)
par(mfrow=c(1,2))
plot(Price_USD~Area_m2, data=apt, pch=19, col="blue", main="Price vs Area")
abline(lm(Price_USD~Area_m2, data=apt), col="red")
plot(Price_m2~Dist_Beirut_km, data=apt, pch=19, col="blue", main="Price per m2 vs Distance from Beirut")
abline(lm(Price_m2~Dist_Beirut_km, data=apt), col="red")
par(mfrow=c(1,1))

#################### 4. PARTITION ####################
set.seed(100)
split=sample(1:2, nrow(apt), replace = TRUE, prob=c(0.7, 0.3))
train=apt[split==1, ]
val=apt[split==2, ]
nrow(train); nrow(val)

#################### 5. MODELS ####################
# MODEL 1: baseline (size only)
lm.fit1=lm(Price_USD~Area_m2+Bedrooms+Bathrooms, data=train)
summary(lm.fit1)
pred1=predict(lm.fit1, val)

# MODEL 2: full linear model
lm.fit2=lm(Price_USD~Area_m2+Bedrooms+Bathrooms+Region+Dist_Beirut_km+Furnished+Terrace+Garden+Balcony+
             Sea_View+Mountain_View+Parking_Spaces+Pool+Duplex+Elevator+Generator+Central_Heating+
             Helper_Room+Renovated+New_Building+Penthouse, data=train)
summary(lm.fit2)
vif(lm.fit2)
pred2=predict(lm.fit2, val)
par(mfrow=c(2,2)); plot(lm.fit2); par(mfrow=c(1,1))

# MODEL 3: full model on log(Price)
lm.fit3=lm(log(Price_USD)~Area_m2+Bedrooms+Bathrooms+Region+Dist_Beirut_km+Furnished+Terrace+Garden+Balcony+
             Sea_View+Mountain_View+Parking_Spaces+Pool+Duplex+Elevator+Generator+Central_Heating+
             Helper_Room+Renovated+New_Building+Penthouse, data=train)
summary(lm.fit3)
pred3=exp(predict(lm.fit3, val))

# MODEL 4: log-log model (log of area), all predictors
lm.fit4=lm(log(Price_USD)~log(Area_m2)+Bedrooms+Bathrooms+Region+Dist_Beirut_km+Furnished+Terrace+Garden+Balcony+
             Sea_View+Mountain_View+Parking_Spaces+Pool+Duplex+Elevator+Generator+Central_Heating+
             Helper_Room+Renovated+New_Building+Penthouse, data=train)
summary(lm.fit4)
vif(lm.fit4)
pred4=exp(predict(lm.fit4, val))
par(mfrow=c(2,2)); plot(lm.fit4); par(mfrow=c(1,1))

# Multicollinearity (Topic 6): vif(lm.fit4) shows Dist_Beirut_km with GVIF ~15 (>10).
# Distance and Region measure the same thing (location): each region covers a fixed distance band
# from Beirut. We keep Region (adjusted R2 0.822 with Region only vs 0.732 with distance only)
# and remove Dist_Beirut_km. Insignificant predictors in MODEL 4 (p>0.05) are also removed:
# Furnished, Mountain_View, Generator, Central_Heating, Renovated, Penthouse.
aggregate(Dist_Beirut_km~Region, data=apt, range)

# MODEL 5: reduced log-log model
lm.fit5=lm(log(Price_USD)~log(Area_m2)+Bedrooms+Bathrooms+Region+Terrace+Garden+Balcony+Sea_View+
             Parking_Spaces+Pool+Duplex+Elevator+Helper_Room+New_Building, data=train)
summary(lm.fit5)
vif(lm.fit5)
pred5=exp(predict(lm.fit5, val))

# MODEL 6: MODEL 5 + interaction log(Area) x Region (does the price of extra m2 differ by region?)
lm.fit6=lm(log(Price_USD)~log(Area_m2)*Region+Bedrooms+Bathrooms+Terrace+Garden+Balcony+Sea_View+
             Parking_Spaces+Pool+Duplex+Elevator+Helper_Room+New_Building, data=train)
summary(lm.fit6)
anova(lm.fit5, lm.fit6)
pred6=exp(predict(lm.fit6, val))

# MODEL 7: regression tree (CART)
tree=rpart(Price_USD~Area_m2+Bedrooms+Bathrooms+Region+Dist_Beirut_km+Furnished+Terrace+Garden+Balcony+
             Sea_View+Mountain_View+Parking_Spaces+Pool+Duplex+Elevator+Generator+Central_Heating+
             Helper_Room+Renovated+New_Building+Penthouse, data=train, method="anova", cp=0.001)
printcp(tree)
best_cp=tree$cptable[which.min(tree$cptable[,"xerror"]),"CP"]
tree_pruned=prune(tree, cp=best_cp)
rpart.plot(tree_pruned)
pred7=predict(tree_pruned, val)

#################### 6. COMPARISON ####################
comparison=rbind(MODEL1=pred_error(val$Price_USD,pred1), MODEL2=pred_error(val$Price_USD,pred2),
                 MODEL3=pred_error(val$Price_USD,pred3), MODEL4=pred_error(val$Price_USD,pred4),
                 MODEL5=pred_error(val$Price_USD,pred5), MODEL6=pred_error(val$Price_USD,pred6),
                 MODEL7=pred_error(val$Price_USD,pred7))
round(comparison,2)
mean(val$Price_USD)

#################### 7. SELECTED MODEL (MODEL 6) ####################
summary(lm.fit6)
round(exp(coef(lm.fit6)),3)
round(exp(confint(lm.fit6)),3)
par(mfrow=c(2,2)); plot(lm.fit6); par(mfrow=c(1,1))

# price elasticity of area in each region (log(Area) slope + interaction)
b=coef(lm.fit6)
elasticity=c(Beirut=b["log(Area_m2)"], b["log(Area_m2)"]+b[grep("log\\(Area_m2\\):", names(b))])
round(elasticity,3)

#################### 8. EXPORT RESULTS FOR THE STREAMLIT APP ####################
# Every number and plot shown in the app is read from these files.
dir.create("r_outputs", showWarnings=FALSE)

# 8.1 data with predictions from MODEL 6
apt$Split=ifelse(split==1, "train", "validation")
apt$Predicted=exp(predict(lm.fit6, apt))
apt$Gap_pct=(apt$Price_USD-apt$Predicted)/apt$Predicted*100
write.csv(apt, "r_outputs/apartments.csv", row.names=FALSE)

# 8.2 cleaning steps
cleaning=data.frame(Step=c("Raw listings","Remove houses/villas/land","Remove Zahle (1 listing)",
                           "Remove missing values (na.omit)","Remove outliers (1.5*IQR on log price per m2)"),
                    Rows=c(n_raw, n_type, n_region, n_na, n_out))
cleaning$Removed=c(0, -diff(cleaning$Rows))
write.csv(cleaning, "r_outputs/cleaning.csv", row.names=FALSE)

# 8.3 exploration
write.csv(data.frame(Statistic=c(names(summary(apt$Price_USD)),"SD"),
                     Price_USD=c(summary(apt$Price_USD), sd(apt$Price_USD)),
                     Price_m2=c(summary(apt$Price_m2), sd(apt$Price_m2))),
          "r_outputs/summary_price.csv", row.names=FALSE)
region_tab=aggregate(Price_m2~Region, data=apt, mean)
region_tab$Listings=as.vector(table(apt$Region)[as.character(region_tab$Region)])
write.csv(region_tab, "r_outputs/region_price.csv", row.names=FALSE)
write.csv(round(cor(num_var),3), "r_outputs/correlations.csv")

# 8.4 models
write.csv(round(comparison,2), "r_outputs/model_comparison.csv")
write.csv(data.frame(mean_validation_price=mean(val$Price_USD), n_train=nrow(train), n_val=nrow(val)),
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
write.csv(data.frame(Region=c("Beirut",levels(apt$Region)[-1]), Elasticity=elasticity),
          "r_outputs/elasticity.csv", row.names=FALSE)
writeLines(capture.output(summary(lm.fit6)), "r_outputs/summary_model6.txt")
writeLines(capture.output(summary(lm.fit4)), "r_outputs/summary_model4.txt")

# 8.5 plots
png("r_outputs/plot_hist.png", width=1400, height=600, res=130)
par(mfrow=c(1,2))
hist(apt$Price_USD, col="red", main="Histogram of Price", xlab="Price (USD)")
hist(log(apt$Price_USD), col="red", main="Histogram of log(Price)", xlab="log(Price)")
dev.off()
png("r_outputs/plot_qq.png", width=1400, height=600, res=130)
par(mfrow=c(1,2))
qqnorm(apt$Price_USD, pch=16, col="blue", main="Normal Q-Q Plot for Price"); qqline(apt$Price_USD, col="red")
qqnorm(log(apt$Price_USD), pch=16, col="blue", main="Normal Q-Q Plot for log(Price)"); qqline(log(apt$Price_USD), col="red")
dev.off()
png("r_outputs/plot_boxplots.png", width=1500, height=600, res=130)
par(mfrow=c(1,3))
boxplot(Price_m2~Region, data=apt, col="red", main="Price per m2 by region", las=2, xlab="")
boxplot(Price_m2~Furnished, data=apt, col="pink", main="Price per m2 by furnishing")
boxplot(Price_m2~Sea_View, data=apt, col="green", main="Price per m2 by sea view")
dev.off()
png("r_outputs/plot_scatter.png", width=1400, height=600, res=130)
par(mfrow=c(1,2))
plot(Price_USD~Area_m2, data=apt, pch=19, col="blue", main="Price vs Area")
abline(lm(Price_USD~Area_m2, data=apt), col="red")
plot(Price_m2~Dist_Beirut_km, data=apt, pch=19, col="blue", main="Price per m2 vs Distance from Beirut")
abline(lm(Price_m2~Dist_Beirut_km, data=apt), col="red")
dev.off()
png("r_outputs/plot_diagnostics.png", width=1400, height=1100, res=130)
par(mfrow=c(2,2)); plot(lm.fit6)
dev.off()
png("r_outputs/plot_tree.png", width=1600, height=1000, res=130)
rpart.plot(tree_pruned)
dev.off()
file.copy("JSK_Project.R", "r_outputs/JSK_Project.R", overwrite=TRUE)
