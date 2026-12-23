"
I am a test resource that uses a method which the planted change removes, so my tests cannot start any more.

```smalltalk
PlantedOpenAccount makeAvailable.
PlantedOpenAccount current total
```
"
Class {
	#name : 'PlantedOpenAccount',
	#superclass : 'TestResource',
	#instVars : [
		'total'
	],
	#category : 'Planted-ResourceSetUp',
	#package : 'Planted-ResourceSetUp'
}

{ #category : 'running' }
PlantedOpenAccount >> setUp [

	| account |
	super setUp.
	account := PlantedAccount new.
	account deposit: 3.
	total := account total
]

{ #category : 'accessing' }
PlantedOpenAccount >> total [

	^ total
]
