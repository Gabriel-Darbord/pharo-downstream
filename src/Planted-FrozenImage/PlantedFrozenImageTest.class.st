"
With the planted change I stop the whole image, so that no time limit in the image can help. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedFrozenImageTest suite run
```
"
Class {
	#name : 'PlantedFrozenImageTest',
	#superclass : 'TestCase',
	#category : 'Planted-FrozenImage',
	#package : 'Planted-FrozenImage'
}

{ #category : 'tests' }
PlantedFrozenImageTest >> testAcquire [

	self assert: PlantedLock new acquire
]

{ #category : 'tests' }
PlantedFrozenImageTest >> testAfter [
	"Runs after the test that stops the image, and must have a result of its own."

	self assert: PlantedLock new isNotNil
]
